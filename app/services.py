from decimal import Decimal

from aiogram import Bot
from aiogram.utils.markdown import hbold
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.catalog import CatalogItem
from app.models import CartItem, Order, OrderItem


def add_to_cart(session: Session, tg_user_id: int, item: CatalogItem) -> CartItem:
    cart_item = CartItem(
        tg_user_id=tg_user_id,
        brand=item.brand,
        category=item.category,
        model=item.model,
        name=item.name,
        price=item.price,
        currency=item.currency,
        source_id=item.source_id,
    )
    session.add(cart_item)
    session.commit()
    session.refresh(cart_item)
    return cart_item


def get_cart(session: Session, tg_user_id: int) -> list[CartItem]:
    stmt = select(CartItem).where(CartItem.tg_user_id == tg_user_id).order_by(CartItem.created_at.asc())
    return list(session.scalars(stmt))


def clear_cart(session: Session, tg_user_id: int) -> None:
    session.execute(delete(CartItem).where(CartItem.tg_user_id == tg_user_id))
    session.commit()


def create_order(
    session: Session,
    *,
    tg_user_id: int,
    tg_username: str | None,
    tg_full_name: str | None,
) -> Order | None:
    cart_items = get_cart(session, tg_user_id)
    if not cart_items:
        return None

    total_amount = sum(Decimal(str(item.price)) for item in cart_items)
    currency = cart_items[0].currency
    order = Order(
        tg_user_id=tg_user_id,
        tg_username=tg_username,
        tg_full_name=tg_full_name,
        total_amount=float(total_amount),
        currency=currency,
        status="new",
    )
    session.add(order)
    session.flush()

    for item in cart_items:
        session.add(
            OrderItem(
                order_id=order.id,
                brand=item.brand,
                category=item.category,
                model=item.model,
                name=item.name,
                price=item.price,
                currency=item.currency,
                source_id=item.source_id,
            )
        )

    session.execute(delete(CartItem).where(CartItem.tg_user_id == tg_user_id))
    session.commit()
    stmt = select(Order).options(selectinload(Order.items)).where(Order.id == order.id)
    return session.scalars(stmt).one()


def get_orders(session: Session, tg_user_id: int) -> list[Order]:
    stmt = (
        select(Order)
        .options(selectinload(Order.items))
        .where(Order.tg_user_id == tg_user_id)
        .order_by(Order.created_at.desc())
    )
    return list(session.scalars(stmt))


def format_price(value: float, currency: str) -> str:
    amount = int(value) if float(value).is_integer() else round(value, 2)
    amount_text = f"{amount:,}".replace(",", " ")
    return f"{amount_text} {currency}"


def build_cart_text(items: list[CartItem], delivery_text: str) -> str:
    if not items:
        return "Корзина пуста."

    lines = [hbold("Корзина"), ""]
    total = Decimal("0")
    currency = items[0].currency
    for index, item in enumerate(items, start=1):
        total += Decimal(str(item.price))
        lines.append(f"{index}. {item.name}")
        lines.append(f"   {item.model} | {format_price(float(item.price), item.currency)}")
        if item.category:
            lines.append(f"   {item.brand} / {item.category}")
        else:
            lines.append(f"   {item.brand}")
        lines.append("")

    lines.append(f"{hbold('Итого:')} {format_price(float(total), currency)}")
    lines.append(delivery_text)
    return "\n".join(lines)


def build_orders_text(orders: list[Order]) -> str:
    if not orders:
        return "У вас пока нет заказов."

    lines = [hbold("Ваши заказы"), ""]
    for order in orders[:10]:
        lines.append(
            f"Заказ #{order.id} | {format_price(float(order.total_amount), order.currency)} | статус: {order.status}"
        )
        for item in order.items[:5]:
            lines.append(f"• {item.name} ({item.model})")
        lines.append("")
    return "\n".join(lines)


async def notify_admin_about_order(bot: Bot, admin_chat_id: int, order: Order) -> None:
    lines = [hbold("Новый заказ"), ""]
    lines.append(f"{hbold('Заказ:')} #{order.id}")
    lines.append(f"{hbold('Клиент:')} {order.tg_full_name or 'Неизвестно'}")
    if order.tg_username:
        lines.append(f"{hbold('Username:')} @{order.tg_username}")
    lines.append(f"{hbold('Telegram ID:')} {order.tg_user_id}")
    lines.append(f"{hbold('Сумма:')} {format_price(float(order.total_amount), order.currency)}")
    lines.append("")
    for item in order.items:
        lines.append(f"• {item.name} | {item.model} | {format_price(float(item.price), item.currency)}")
    await bot.send_message(admin_chat_id, "\n".join(lines))
