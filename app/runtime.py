from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message, Update
from aiogram.utils.keyboard import InlineKeyboardBuilder
from fastapi import FastAPI, Header, HTTPException

from app.catalog import catalog
from app.config import get_settings
from app.db import Base, engine, get_session
from app.keyboards import (
    brands_keyboard,
    cart_keyboard,
    categories_keyboard,
    home_keyboard,
    models_keyboard,
    product_keyboard,
)
from app.services import (
    add_to_cart,
    build_cart_text,
    build_orders_text,
    clear_cart,
    create_order,
    format_price,
    get_cart,
    get_orders,
    notify_admin_about_order,
)


settings = get_settings()
bot = Bot(
    token=settings.bot_token,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()


async def show_home(message: Message, text: str | None = None) -> None:
    await message.answer(
        text or "Главное меню. Выберите раздел ниже.",
        reply_markup=home_keyboard(),
    )


async def show_brands(target: Message | CallbackQuery) -> None:
    await catalog.ensure_loaded()
    text = "Список брендов"
    markup = brands_keyboard(catalog.brands())
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=markup)
        await target.answer()
    else:
        await target.answer(text, reply_markup=markup)


async def show_brand(callback: CallbackQuery, brand: str) -> None:
    await catalog.ensure_loaded()
    categories = catalog.categories_for_brand(brand)
    if categories:
        await callback.message.edit_text(
            f"Категории бренда {brand}",
            reply_markup=categories_keyboard(brand, categories),
        )
        await callback.answer()
        return

    await show_models(callback, brand, None)


async def show_models(callback: CallbackQuery, brand: str, category: str | None) -> None:
    await catalog.ensure_loaded()
    models = catalog.models(brand, category)
    title = f"Список моделей {brand}"
    if category:
        title = f"Список моделей {brand} - {category}"
    await callback.message.edit_text(
        title,
        reply_markup=models_keyboard(brand, models, category),
    )
    await callback.answer()


async def show_products(callback: CallbackQuery, brand: str, category: str | None, model: str) -> None:
    await catalog.ensure_loaded()
    items = catalog.items_for_model(brand, model, category)
    if not items:
        await callback.answer("Товары не найдены", show_alert=True)
        return

    if len(items) == 1:
        item = items[0]
        lines = [item.name, format_price(item.price, item.currency)]
        if item.stock:
            lines.append(item.stock)
        if item.description:
            lines.append(item.description)
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=product_keyboard(item.source_id, brand, model, category),
        )
        await callback.answer()
        return

    builder = InlineKeyboardBuilder()
    for item in items:
        builder.button(
            text=f"{item.name} | {format_price(item.price, item.currency)}",
            callback_data=f"product:{item.source_id}:{brand}:{category or '-'}:{model}",
        )
    builder.button(text="Назад", callback_data=f"nav:category:{brand}:{category}" if category else f"nav:brand:{brand}")
    builder.button(text="Домой", callback_data="nav:home")
    builder.adjust(1)
    await callback.message.edit_text(
        f"Прайс {brand} {model}",
        reply_markup=builder.as_markup(),
    )
    await callback.answer()


async def show_cart_message(target: Message | CallbackQuery) -> None:
    user_id = target.from_user.id
    with get_session() as session:
        items = get_cart(session, user_id)

    text = build_cart_text(items, settings.delivery_text)
    markup = cart_keyboard(bool(items))
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, reply_markup=markup)
        await target.answer()
    else:
        await target.answer(text, reply_markup=markup)


async def show_orders_message(message: Message) -> None:
    with get_session() as session:
        orders = get_orders(session, message.from_user.id)
    await message.answer(build_orders_text(orders), reply_markup=home_keyboard())


def register_handlers() -> None:
    @dp.message(CommandStart())
    async def cmd_start(message: Message) -> None:
        await catalog.ensure_loaded()
        await show_home(message, "Бот с прайс-листом готов. Откройте список брендов или корзину.")

    @dp.message(Command("refresh_prices"))
    async def cmd_refresh_prices(message: Message) -> None:
        if message.from_user.id != settings.admin_chat_id:
            await message.answer("Команда доступна только администратору.")
            return

        try:
            await catalog.ensure_loaded(force=True)
        except Exception as exc:  # noqa: BLE001
            await message.answer(f"Не удалось обновить прайс: {exc}")
            return

        await message.answer(f"Прайс обновлён. Загружено позиций: {len(catalog._items)}")

    @dp.message(F.text == "Список брендов")
    async def brands_entry(message: Message) -> None:
        await show_brands(message)

    @dp.message(F.text == "Корзина")
    async def cart_entry(message: Message) -> None:
        await show_cart_message(message)

    @dp.message(F.text == "Заказы")
    async def orders_entry(message: Message) -> None:
        await show_orders_message(message)

    @dp.message(F.text == "Поддержка")
    async def support_entry(message: Message) -> None:
        await message.answer(f"{settings.support_text}\n{settings.support_url}", reply_markup=home_keyboard())

    @dp.callback_query(F.data == "nav:home")
    async def nav_home(callback: CallbackQuery) -> None:
        await callback.message.answer("Возвращение на домашнюю страницу", reply_markup=home_keyboard())
        await callback.answer()

    @dp.callback_query(F.data == "nav:brands")
    async def nav_brands(callback: CallbackQuery) -> None:
        await show_brands(callback)

    @dp.callback_query(F.data.startswith("brand:"))
    async def brand_selected(callback: CallbackQuery) -> None:
        _, brand = callback.data.split(":", maxsplit=1)
        await show_brand(callback, brand)

    @dp.callback_query(F.data.startswith("category:"))
    async def category_selected(callback: CallbackQuery) -> None:
        _, brand, category = callback.data.split(":", maxsplit=2)
        await show_models(callback, brand, category)

    @dp.callback_query(F.data.startswith("model:"))
    async def model_selected(callback: CallbackQuery) -> None:
        _, brand, category, model = callback.data.split(":", maxsplit=3)
        await show_products(callback, brand, None if category == "-" else category, model)

    @dp.callback_query(F.data.startswith("product:"))
    async def product_selected(callback: CallbackQuery) -> None:
        _, source_id, brand, category, model = callback.data.split(":", maxsplit=4)
        item = catalog.get_item(source_id)
        if item is None:
            await callback.answer("Позиция не найдена в прайсе", show_alert=True)
            return
        lines = [item.name, format_price(item.price, item.currency)]
        if item.stock:
            lines.append(item.stock)
        if item.description:
            lines.append(item.description)
        await callback.message.edit_text(
            "\n".join(lines),
            reply_markup=product_keyboard(source_id, brand, model, None if category == "-" else category),
        )
        await callback.answer()

    @dp.callback_query(F.data.startswith("nav:brand:"))
    async def nav_brand(callback: CallbackQuery) -> None:
        _, _, brand = callback.data.split(":", maxsplit=2)
        await show_brand(callback, brand)

    @dp.callback_query(F.data.startswith("nav:category:"))
    async def nav_category(callback: CallbackQuery) -> None:
        _, _, brand, category = callback.data.split(":", maxsplit=3)
        await show_models(callback, brand, category)

    @dp.callback_query(F.data.startswith("nav:model:"))
    async def nav_model(callback: CallbackQuery) -> None:
        _, _, brand, category, model = callback.data.split(":", maxsplit=4)
        await show_products(callback, brand, None if category == "-" else category, model)

    @dp.callback_query(F.data.startswith("cart:add:"))
    async def cart_add(callback: CallbackQuery) -> None:
        _, _, source_id = callback.data.split(":", maxsplit=2)
        await catalog.ensure_loaded()
        item = catalog.get_item(source_id)
        if item is None:
            await callback.answer("Позиция не найдена в прайсе", show_alert=True)
            return

        with get_session() as session:
            add_to_cart(session, callback.from_user.id, item)
        await callback.answer("Добавлено в корзину")

    @dp.callback_query(F.data == "cart:open")
    async def cart_open_handler(callback: CallbackQuery) -> None:
        await show_cart_message(callback)

    @dp.callback_query(F.data == "cart:clear")
    async def cart_clear_handler(callback: CallbackQuery) -> None:
        with get_session() as session:
            clear_cart(session, callback.from_user.id)
        await callback.message.edit_text("Корзина очищена.", reply_markup=cart_keyboard(False))
        await callback.answer()

    @dp.callback_query(F.data == "order:create")
    async def order_create_handler(callback: CallbackQuery) -> None:
        with get_session() as session:
            order = create_order(
                session,
                tg_user_id=callback.from_user.id,
                tg_username=callback.from_user.username,
                tg_full_name=callback.from_user.full_name,
            )

        if order is None:
            await callback.answer("Корзина пуста", show_alert=True)
            return

        await notify_admin_about_order(bot, settings.admin_chat_id, order)
        await callback.message.edit_text(
            f"Заказ #{order.id} создан. Менеджер свяжется с вами.",
            reply_markup=cart_keyboard(False),
        )
        await callback.answer()

    @dp.message()
    async def fallback(message: Message) -> None:
        await show_home(message, "Используйте кнопки меню для работы с каталогом и заказами.")


register_handlers()


def create_fastapi_app() -> FastAPI:
    app = FastAPI(title="Telegram Price Bot")

    @app.on_event("startup")
    async def on_startup() -> None:
        Base.metadata.create_all(bind=engine)
        await catalog.ensure_loaded()

    @app.get("/")
    async def healthcheck() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/telegram/webhook")
    async def telegram_webhook(
        update: dict,
        x_telegram_bot_api_secret_token: str | None = Header(default=None),
    ) -> dict[str, bool]:
        if x_telegram_bot_api_secret_token != settings.telegram_webhook_secret:
            raise HTTPException(status_code=401, detail="Invalid webhook secret")

        telegram_update = Update.model_validate(update, context={"bot": bot})
        await dp.feed_webhook_update(bot, telegram_update)
        return {"ok": True}

    return app
