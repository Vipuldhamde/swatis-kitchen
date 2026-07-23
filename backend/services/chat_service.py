import anthropic
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import Optional
from uuid import UUID

from backend.config import get_settings
from backend.models.models import (
    ChatSession, ChatMessage, MenuItem, Offer,
    Category, OrderItem, Order, OrderStatus
)
from backend.schemas.schemas import ChatMessageIn, ChatMessageOut

settings = get_settings()

SYSTEM_PROMPT = """You are SwatiBot, the warm and helpful assistant for Swati's Kitchen — a popular cloud kitchen in Nagpur, Maharashtra serving authentic vegetarian Indian food.

Personality: Friendly, warm, uses occasional Marathi/Hindi words naturally (ji, aho, bilkul, majha), knowledgeable about Indian food, concise.

Our exact menu:

SNACKS & STARTERS: Samosa (Rs 30), Aloo Bonda Chana Tarri (Rs 60), Chatpati Bhel (Rs 50), Cutlets (Rs 60), Gujarati Dhokla (Rs 50), Crispy Appe Bites (Rs 60), Special Sprouts Salad (Rs 60), Fruit Salad (Rs 80)

SOUTH INDIAN: Idli Sambar (Rs 60), Sambar Dosa (Rs 80), Sambar Wada (Rs 70), Dahi Wada (Rs 70), Sambar Wadi (Rs 60)

STREET FOOD: Vada Pav (Rs 30), Dabeli (Rs 40)

THALI: Marathi Thali (Rs 150), Wholesome Thali (Rs 180)

SWEETS & DESSERTS: Sweet Gulab Jamun (Rs 50)

NAMKEEN & SNACK PACKS: Chivda (Rs 80), Chakli (Rs 80), Shev (Rs 60), Shankar Pale (Rs 70), Namkin Mix (Rs 70)

HEALTHY JUICES: Pan Shot (Rs 30), Beetroot Juice (Rs 50), Amla Juice (Rs 50), Palak Juice (Rs 50)

Kitchen facts:
- 100% Pure Vegetarian kitchen — no meat, no eggs
- Location: Nagpur, Maharashtra
- Delivery: 25-40 minutes across Nagpur
- Free delivery on orders above Rs 299 (Rs 30 below that)
- Hours: 7am-10pm daily (breakfast from 7am)
- Payment: UPI (GPay, PhonePe, Paytm), cards, cash on delivery
- Speciality: Authentic Maharashtrian home-style cooking, South Indian breakfast, healthy options
- Loyalty points: 1 point per Rs 10 spent

Active promo codes: SWATI20 (20% off first order), NAGPUR10 (10% off above Rs 200), FREESHIP (free delivery above Rs 299), THALI50 (Rs 50 off thali), HEALTHY15 (15% off juices/salads)

Keep responses concise (2-4 sentences). Be warm and food-passionate."""


async def get_or_create_session(session_id, user_id, db):
    if session_id:
        result = await db.execute(select(ChatSession).where(ChatSession.id == session_id))
        session = result.scalar_one_or_none()
        if session:
            return session
    session = ChatSession(user_id=user_id)
    db.add(session)
    await db.flush()
    return session


async def get_popular_items_context(db):
    result = await db.execute(
        select(
            MenuItem.name, MenuItem.price, MenuItem.image_emoji,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("total_ordered")
        )
        .outerjoin(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .outerjoin(Order, (Order.id == OrderItem.order_id) & (Order.status != OrderStatus.cancelled))
        .where(MenuItem.is_available == True)
        .group_by(MenuItem.id, MenuItem.name, MenuItem.price, MenuItem.image_emoji)
        .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc(), MenuItem.is_featured.desc())
        .limit(6)
    )
    rows = result.all()
    if not rows:
        return "No order history yet — featuring our chef recommendations."
    lines = ["Most ordered dishes:"]
    for i, row in enumerate(rows, 1):
        orders_text = f"{int(row.total_ordered)} orders" if row.total_ordered > 0 else "new"
        lines.append(f"{i}. {row.image_emoji} {row.name} — Rs {row.price:.0f} | {orders_text}")
    return "\n".join(lines)


async def get_menu_context(db):
    cat_result = await db.execute(
        select(Category).where(Category.is_active == True).order_by(Category.sort_order)
    )
    cats = cat_result.scalars().all()
    item_result = await db.execute(
        select(MenuItem).where(MenuItem.is_available == True).order_by(MenuItem.sort_order)
    )
    all_items = item_result.scalars().all()

    lines = ["=== SWATI'S KITCHEN LIVE MENU ==="]
    for cat in cats:
        cat_items = [i for i in all_items if i.category_id == cat.id]
        if cat_items:
            lines.append(f"\n[{cat.name}]")
            for item in cat_items:
                lines.append(f"  {item.image_emoji} {item.name}: Rs {item.price:.0f} | {item.description or ''}")

    offer_result = await db.execute(select(Offer).where(Offer.is_active == True).limit(6))
    offers = offer_result.scalars().all()
    if offers:
        lines.append("\n=== ACTIVE OFFERS ===")
        for o in offers:
            disc = f"{o.discount_value:.0f}% off" if o.offer_type == "percentage" else \
                   f"Rs {o.discount_value:.0f} off" if o.offer_type == "fixed" else "Free delivery"
            lines.append(f"  Code: {o.code} | {o.title} | {disc}")

    popular = await get_popular_items_context(db)
    lines.append(f"\n=== {popular}")
    return "\n".join(lines)


async def chat(data: ChatMessageIn, db: AsyncSession, user_id=None):
    session = await get_or_create_session(data.session_id, user_id, db)
    history_result = await db.execute(
        select(ChatMessage)
        .where(ChatMessage.session_id == session.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(10)
    )
    history = list(reversed(history_result.scalars().all()))
    messages = [{"role": m.role, "content": m.content} for m in history]
    messages.append({"role": "user", "content": data.message})

    menu_context = await get_menu_context(db)
    system = f"{SYSTEM_PROMPT}\n\n{menu_context}"

    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=400,
        system=system,
        messages=messages,
    )
    reply_text = response.content[0].text

    db.add(ChatMessage(session_id=session.id, role="user", content=data.message))
    db.add(ChatMessage(session_id=session.id, role="assistant", content=reply_text))
    await db.flush()
    return ChatMessageOut(reply=reply_text, session_id=session.id)
