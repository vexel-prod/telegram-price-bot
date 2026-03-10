from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup


def home_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Список брендов")],
            [KeyboardButton(text="Корзина"), KeyboardButton(text="Заказы")],
            [KeyboardButton(text="Поддержка")],
        ],
        resize_keyboard=True,
    )


def brands_keyboard(brands: list[str]) -> InlineKeyboardMarkup:
    rows = [[InlineKeyboardButton(text=brand, callback_data=f"brand:{brand}")] for brand in brands]
    rows.append([InlineKeyboardButton(text="Домой", callback_data="nav:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def categories_keyboard(brand: str, categories: list[str]) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=category, callback_data=f"category:{brand}:{category}")]
        for category in categories
    ]
    rows.append([InlineKeyboardButton(text="Назад", callback_data="nav:brands")])
    rows.append([InlineKeyboardButton(text="Домой", callback_data="nav:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def models_keyboard(brand: str, models: list[str], category: str | None = None) -> InlineKeyboardMarkup:
    prefix = f"model:{brand}:{category or '-'}:"
    rows = [[InlineKeyboardButton(text=model, callback_data=f"{prefix}{model}")] for model in models]
    back_target = f"nav:brand:{brand}" if category is None else f"nav:category:{brand}:{category}"
    rows.append([InlineKeyboardButton(text="Назад", callback_data=back_target)])
    rows.append([InlineKeyboardButton(text="Домой", callback_data="nav:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def product_keyboard(source_id: str, brand: str, model: str, category: str | None = None) -> InlineKeyboardMarkup:
    back_target = f"nav:model:{brand}:{category or '-'}:{model}"
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Добавить в корзину", callback_data=f"cart:add:{source_id}")],
            [
                InlineKeyboardButton(text="Назад", callback_data=back_target),
                InlineKeyboardButton(text="Домой", callback_data="nav:home"),
            ],
        ]
    )


def cart_keyboard(can_checkout: bool) -> InlineKeyboardMarkup:
    rows = []
    if can_checkout:
        rows.append([InlineKeyboardButton(text="Оформить заказ", callback_data="order:create")])
        rows.append([InlineKeyboardButton(text="Очистить корзину", callback_data="cart:clear")])
    rows.append([InlineKeyboardButton(text="Домой", callback_data="nav:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
