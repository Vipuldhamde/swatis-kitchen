from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.database import get_db
from backend.routers.auth import optional_user
from backend.models.models import User, MenuItem, Offer, OrderItem, Order, OrderStatus
from backend.schemas.schemas import ChatMessageIn, ChatMessageOut
from backend.services.chat_service import chat
from backend.config import get_settings
from typing import Optional
import uuid

router = APIRouter(prefix="/api/chat", tags=["chat"])
settings = get_settings()


@router.post("", response_model=ChatMessageOut)
async def send_message(
    data: ChatMessageIn,
    db: AsyncSession = Depends(get_db),
    user: Optional[User] = Depends(optional_user),
):
    if not settings.anthropic_api_key:
        reply = await _fallback_reply(data.message, db)
        return ChatMessageOut(reply=reply, session_id=uuid.uuid4())
    try:
        return await chat(data, db, user.id if user else None)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chat error: {str(e)}")


async def _fallback_reply(message: str, db: AsyncSession) -> str:
    msg = message.lower()

    if any(w in msg for w in ["popular", "best", "top", "recommend", "famous", "trending"]):
        try:
            result = await db.execute(
                select(MenuItem.name, MenuItem.image_emoji, MenuItem.price,
                       func.coalesce(func.sum(OrderItem.quantity), 0).label("total"))
                .outerjoin(OrderItem, OrderItem.menu_item_id == MenuItem.id)
                .outerjoin(Order, (Order.id == OrderItem.order_id) & (Order.status != OrderStatus.cancelled))
                .where(MenuItem.is_available == True)
                .group_by(MenuItem.id, MenuItem.name, MenuItem.image_emoji, MenuItem.price)
                .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc(), MenuItem.is_featured.desc())
                .limit(5)
            )
            items = result.all()
            if items:
                names = [f"{r.image_emoji} {r.name} (Rs {r.price:.0f})" for r in items]
                return f"🔥 Our most loved dishes: {', '.join(names)}. Shall I add any to your cart?"
        except Exception:
            pass
        return "🔥 Customer favourites: Sambar Dosa, Aloo Bonda Chana Tarri, Marathi Thali, Samosa and Vada Pav. All freshly made!"

    if any(w in msg for w in ["offer", "deal", "discount", "promo", "code", "coupon"]):
        try:
            result = await db.execute(select(Offer).where(Offer.is_active == True).limit(5))
            offers = result.scalars().all()
            if offers:
                lines = ["🏷️ Current offers:"]
                for o in offers:
                    disc = f"{o.discount_value:.0f}% off" if o.offer_type == "percentage" else \
                           f"Rs {o.discount_value:.0f} off" if o.offer_type == "fixed" else "Free delivery"
                    lines.append(f"• {o.title} — Code: {o.code} for {disc}")
                lines.append("Use code at checkout!")
                return "\n".join(lines)
        except Exception:
            pass
        return "🏷️ Use SWATI20 for 20% off your first order! NAGPUR10 gives 10% off, THALI50 saves Rs 50 on thali, HEALTHY15 gives 15% off juices. Apply at checkout!"

    if any(w in msg for w in ["thali", "meal", "full meal", "complete"]):
        return "🍽️ We have two thalis: Marathi Thali (Rs 150) with dal, sabji, rice, chapati, papad and salad; and Wholesome Thali (Rs 180) with paneer, extra sabji and dessert. Both freshly made and filling!"

    if any(w in msg for w in ["juice", "drink", "healthy", "beetroot", "amla", "palak", "pan shot"]):
        return "🥤 Our healthy juices: Pan Shot (Rs 30), Beetroot Juice (Rs 50), Amla Juice (Rs 50), Palak Juice (Rs 50). All fresh and cold-pressed! Use code HEALTHY15 for 15% off."

    if any(w in msg for w in ["snack", "namkeen", "chivda", "chakli", "shev", "farsan"]):
        return "🫙 Our homemade Nagpur namkeen: Chivda (Rs 80), Chakli (Rs 80), Shev (Rs 60), Shankar Pale (Rs 70), Namkin Mix (Rs 70). Perfect for gifting and tea-time!"

    if any(w in msg for w in ["dosa", "idli", "south indian", "sambar", "vada", "wada"]):
        return "🫓 South Indian menu: Idli Sambar (Rs 60), Sambar Dosa (Rs 80), Sambar Wada (Rs 70), Dahi Wada (Rs 70), Sambar Wadi (Rs 60). All served fresh with chutney and sambar!"

    if any(w in msg for w in ["vada pav", "dabeli", "street", "bhel", "chaat"]):
        return "🌮 Street food specials: Vada Pav (Rs 30), Dabeli (Rs 40), Chatpati Bhel (Rs 50). Quick bites made fresh!"

    if any(w in msg for w in ["sweet", "gulab", "dessert", "mithai"]):
        return "🍮 Dessert: Sweet Gulab Jamun (Rs 50) — soft khoya balls soaked in rose-cardamom syrup, served warm. Bilkul perfect after a thali!"

    if any(w in msg for w in ["veg", "vegetarian", "non veg", "egg", "meat", "chicken"]):
        return "🌿 Swati's Kitchen is 100% Pure Vegetarian — no meat, no eggs, no non-veg at all. Everything is freshly prepared in our clean vegetarian kitchen. Aho, pure veg!"

    if any(w in msg for w in ["deliver", "time", "long", "wait", "how long", "eta", "hours", "open", "timing"]):
        return "🚀 We deliver across Nagpur in 25-40 minutes! Open daily 7am-10pm. Free delivery on orders above Rs 299 (Rs 30 delivery fee below that)."

    if any(w in msg for w in ["pay", "upi", "gpay", "phonepe", "paytm", "cash", "card"]):
        return "💳 We accept UPI (GPay, PhonePe, Paytm), debit/credit cards and Cash on Delivery. Easy payment, ji!"

    if any(w in msg for w in ["samosa", "aloo bonda", "dhokla", "appe", "cutlet", "sprout", "fruit"]):
        return "🥗 Starters available: Samosa (Rs 30), Aloo Bonda Chana Tarri (Rs 60), Chatpati Bhel (Rs 50), Cutlets (Rs 60), Gujarati Dhokla (Rs 50), Crispy Appe Bites (Rs 60), Special Sprouts Salad (Rs 60), Fruit Salad (Rs 80). All vegetarian!"

    if any(w in msg for w in ["price", "menu", "item", "food", "eat", "order", "what", "available"]):
        return "🍽️ Our menu has Snacks (Rs 30-80), South Indian (Rs 60-80), Street Food (Rs 30-40), Thali (Rs 150-180), Sweets (Rs 50), Namkeen (Rs 60-80) and Fresh Juices (Rs 30-50). All 100% veg!"

    return "Namaste ji! 🙏 I am SwatiBot from Swati's Kitchen, Nagpur. Ask me about our menu, offers, popular dishes, delivery timings or anything else. Kya chahiye aapko today?"
