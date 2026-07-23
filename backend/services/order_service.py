from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from sqlalchemy.orm import selectinload

from backend.models.models import (
    Order, OrderItem, OrderStatusHistory, MenuItem,
    Offer, OfferType, OrderStatus, User
)
from backend.schemas.schemas import OrderCreate
from backend.config import get_settings

settings = get_settings()


async def generate_order_number(db: AsyncSession) -> str:
    result = await db.execute(text("SELECT next_order_number()"))
    return result.scalar()


async def calculate_order_totals(
    items_data: list,
    offer: Optional[Offer],
    db: AsyncSession,
):
    """Fetch menu items, calculate subtotal, apply offer, return pricing dict."""
    subtotal = 0.0
    order_items = []

    for item_data in items_data:
        result = await db.execute(
            select(MenuItem).where(
                MenuItem.id == item_data.menu_item_id,
                MenuItem.is_available == True,
            )
        )
        menu_item = result.scalar_one_or_none()
        if not menu_item:
            raise ValueError(f"Menu item {item_data.menu_item_id} not found or unavailable")

        line = float(menu_item.price) * item_data.quantity
        subtotal += line
        order_items.append({
            "menu_item_id": menu_item.id,
            "name": menu_item.name,
            "price": float(menu_item.price),
            "quantity": item_data.quantity,
            "subtotal": line,
            "special_req": item_data.special_req,
        })

    # Delivery fee
    delivery_fee = (
        0.0 if subtotal >= settings.free_delivery_threshold
        else settings.delivery_fee
    )

    # Discount
    discount_amount = 0.0
    if offer:
        if offer.offer_type == OfferType.percentage and offer.discount_value:
            discount_amount = round(subtotal * float(offer.discount_value) / 100, 2)
        elif offer.offer_type == OfferType.fixed and offer.discount_value:
            discount_amount = min(float(offer.discount_value), subtotal)
        elif offer.offer_type == OfferType.free_delivery:
            delivery_fee = 0.0

    total = subtotal + delivery_fee - discount_amount

    return {
        "subtotal": round(subtotal, 2),
        "delivery_fee": round(delivery_fee, 2),
        "discount_amount": round(discount_amount, 2),
        "total": round(total, 2),
        "order_items": order_items,
    }


async def create_order(
    data: OrderCreate,
    db: AsyncSession,
    user: Optional[User] = None,
) -> Order:
    # Validate offer
    offer = None
    if data.offer_code:
        now = datetime.now(timezone.utc)
        result = await db.execute(
            select(Offer).where(
                Offer.code == data.offer_code.upper(),
                Offer.is_active == True,
                Offer.valid_from <= now,
            )
        )
        offer = result.scalar_one_or_none()
        if not offer:
            raise ValueError("Invalid or expired offer code")

    pricing = await calculate_order_totals(data.items, offer, db)

    # Validate min order for offer
    if offer and pricing["subtotal"] < float(offer.min_order_value):
        raise ValueError(
            f"Minimum order of €{offer.min_order_value:.2f} required for this offer"
        )

    order_number = await generate_order_number(db)
    now = datetime.now(timezone.utc)

    order = Order(
        order_number=order_number,
        user_id=user.id if user else None,
        delivery_address_id=data.delivery_address_id,
        subtotal=pricing["subtotal"],
        delivery_fee=pricing["delivery_fee"],
        discount_amount=pricing["discount_amount"],
        total=pricing["total"],
        offer_id=offer.id if offer else None,
        special_instructions=data.special_instructions,
        estimated_ready_at=now + timedelta(minutes=20),
        estimated_delivery_at=now + timedelta(minutes=40),
    )
    db.add(order)
    await db.flush()

    # Order items
    for item_data in pricing["order_items"]:
        db.add(OrderItem(order_id=order.id, **item_data))

    # Initial status history
    db.add(OrderStatusHistory(
        order_id=order.id,
        status=OrderStatus.pending,
        note="Order received",
        changed_by=user.id if user else None,
    ))

    # Increment offer uses
    if offer:
        offer.uses_count += 1

    # Loyalty points (1 point per euro spent)
    if user:
        user.loyalty_points += int(pricing["total"])

    await db.flush()

    # Reload with relationships
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .where(Order.id == order.id)
    )
    return result.scalar_one()


async def update_order_status(
    order_id: UUID,
    new_status: OrderStatus,
    db: AsyncSession,
    changed_by_id: Optional[UUID] = None,
    note: Optional[str] = None,
) -> Order:
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise ValueError("Order not found")

    order.status = new_status
    if new_status == OrderStatus.delivered:
        order.delivered_at = datetime.now(timezone.utc)

    db.add(OrderStatusHistory(
        order_id=order.id,
        status=new_status,
        note=note,
        changed_by=changed_by_id,
    ))

    await db.flush()
    return order
