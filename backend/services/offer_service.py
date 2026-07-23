"""
Offer / promotion helper utilities.
Core logic lives in routers/offers.py and services/order_service.py.
This module provides standalone helpers for reuse.
"""
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.models.models import Offer, OfferType


async def get_active_offer(code: str, db: AsyncSession) -> Optional[Offer]:
    """Return a valid, active offer by promo code, or None."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Offer).where(
            Offer.code == code.upper(),
            Offer.is_active == True,
            Offer.valid_from <= now,
        )
    )
    offer = result.scalar_one_or_none()
    if not offer:
        return None
    if offer.valid_until and offer.valid_until < now:
        return None
    if offer.max_uses and offer.uses_count >= offer.max_uses:
        return None
    return offer


def calculate_discount(offer: Offer, subtotal: float, delivery_fee: float) -> tuple[float, float]:
    """
    Returns (discount_amount, adjusted_delivery_fee).
    """
    discount = 0.0
    if offer.offer_type == OfferType.percentage and offer.discount_value:
        discount = round(subtotal * float(offer.discount_value) / 100, 2)
    elif offer.offer_type == OfferType.fixed and offer.discount_value:
        discount = min(float(offer.discount_value), subtotal)
    elif offer.offer_type == OfferType.free_delivery:
        delivery_fee = 0.0
    return discount, delivery_fee
