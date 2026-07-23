from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import datetime, timezone
from typing import List

from backend.database import get_db
from backend.models.models import Offer, OfferType
from backend.schemas.schemas import OfferOut, ApplyOfferRequest, ApplyOfferResponse

router = APIRouter(prefix="/api/offers", tags=["offers"])


@router.get("", response_model=List[OfferOut])
async def list_offers(db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Offer).where(
            Offer.is_active == True,
            Offer.valid_from <= now,
        )
    )
    return result.scalars().all()


@router.post("/apply", response_model=ApplyOfferResponse)
async def apply_offer(data: ApplyOfferRequest, db: AsyncSession = Depends(get_db)):
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Offer).where(
            Offer.code == data.code.upper(),
            Offer.is_active == True,
            Offer.valid_from <= now,
        )
    )
    offer = result.scalar_one_or_none()

    if not offer:
        return ApplyOfferResponse(valid=False, discount_amount=0, message="Invalid or expired offer code", offer=None)

    if offer.valid_until and offer.valid_until < now:
        return ApplyOfferResponse(valid=False, discount_amount=0, message="This offer has expired", offer=None)

    if offer.max_uses and offer.uses_count >= offer.max_uses:
        return ApplyOfferResponse(valid=False, discount_amount=0, message="This offer has reached its usage limit", offer=None)

    if data.subtotal < float(offer.min_order_value):
        return ApplyOfferResponse(
            valid=False, discount_amount=0,
            message=f"Minimum order of €{offer.min_order_value:.2f} required",
            offer=None,
        )

    discount = 0.0
    if offer.offer_type == OfferType.percentage and offer.discount_value:
        discount = round(data.subtotal * float(offer.discount_value) / 100, 2)
    elif offer.offer_type == OfferType.fixed and offer.discount_value:
        discount = min(float(offer.discount_value), data.subtotal)
    elif offer.offer_type == OfferType.free_delivery:
        discount = 2.99

    return ApplyOfferResponse(
        valid=True,
        discount_amount=discount,
        message=f"Offer applied! You save €{discount:.2f}",
        offer=OfferOut.model_validate(offer),
    )
