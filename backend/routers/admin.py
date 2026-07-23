from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, cast, Integer, extract
from sqlalchemy.orm import selectinload
from datetime import datetime, date, timedelta, timezone
from typing import List
from uuid import UUID

from backend.database import get_db
from backend.models.models import Order, OrderItem, MenuItem, User, OrderStatus, Category
from backend.schemas.schemas import (
    AdminDashboard, DashboardStats, OrderOut,
    OrderStatusUpdate, RevenueByHour, TopMenuItem,
    MenuItemCreate, MenuItemOut, MenuItemUpdate
)
from backend.routers.auth import require_admin
from backend.services.order_service import update_order_status
from backend.models.models import MenuItem as MenuItemModel

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/dashboard", response_model=AdminDashboard)
async def dashboard(
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    today_start = datetime.combine(date.today(), datetime.min.time()).replace(tzinfo=timezone.utc)
    week_start = today_start - timedelta(days=7)

    # Today's stats
    today_orders_result = await db.execute(
        select(func.count(Order.id), func.coalesce(func.sum(Order.total), 0))
        .where(Order.created_at >= today_start)
        .where(Order.status != OrderStatus.cancelled)
    )
    today_count, today_revenue = today_orders_result.one()

    avg_order = float(today_revenue) / today_count if today_count else 0

    # Active orders
    active_result = await db.execute(
        select(func.count(Order.id)).where(
            Order.status.in_([
                OrderStatus.confirmed, OrderStatus.preparing,
                OrderStatus.ready, OrderStatus.out_for_delivery,
            ])
        )
    )
    active_orders = active_result.scalar()

    pending_result = await db.execute(
        select(func.count(Order.id)).where(Order.status == OrderStatus.pending)
    )
    pending_orders = pending_result.scalar()

    # Weekly revenue
    weekly_result = await db.execute(
        select(func.coalesce(func.sum(Order.total), 0))
        .where(Order.created_at >= week_start)
        .where(Order.status != OrderStatus.cancelled)
    )
    weekly_revenue = float(weekly_result.scalar())

    # Total customers
    customers_result = await db.execute(select(func.count(User.id)))
    total_customers = customers_result.scalar()

    # Recent orders (last 20)
    recent_result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .order_by(Order.created_at.desc())
        .limit(20)
    )
    recent_orders = recent_result.scalars().all()

    # Revenue by hour (today)
    hour_result = await db.execute(
        select(
            extract("hour", Order.created_at).label("hour"),
            func.count(Order.id).label("orders"),
            func.coalesce(func.sum(Order.total), 0).label("revenue"),
        )
        .where(Order.created_at >= today_start)
        .where(Order.status != OrderStatus.cancelled)
        .group_by(extract("hour", Order.created_at))
        .order_by(extract("hour", Order.created_at))
    )
    revenue_by_hour = [
        RevenueByHour(hour=int(r.hour), orders=r.orders, revenue=float(r.revenue))
        for r in hour_result.all()
    ]

    # Top menu items (last 7 days)
    top_items_result = await db.execute(
        select(
            MenuItem.name,
            MenuItem.image_emoji,
            func.sum(OrderItem.quantity).label("order_count"),
            func.sum(OrderItem.subtotal).label("revenue"),
        )
        .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.created_at >= week_start)
        .where(Order.status != OrderStatus.cancelled)
        .group_by(MenuItem.id, MenuItem.name, MenuItem.image_emoji)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
    )
    top_items = [
        TopMenuItem(
            name=r.name,
            image_emoji=r.image_emoji,
            order_count=int(r.order_count),
            revenue=float(r.revenue),
        )
        for r in top_items_result.all()
    ]

    return AdminDashboard(
        stats=DashboardStats(
            today_revenue=float(today_revenue),
            today_orders=today_count,
            avg_order_value=round(avg_order, 2),
            active_orders=active_orders,
            pending_orders=pending_orders,
            weekly_revenue=weekly_revenue,
            total_customers=total_customers,
        ),
        recent_orders=[OrderOut.model_validate(o) for o in recent_orders],
        revenue_by_hour=revenue_by_hour,
        top_items=top_items,
    )


@router.get("/orders", response_model=List[OrderOut])
async def list_all_orders(
    status: str = None,
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    stmt = (
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .order_by(Order.created_at.desc())
        .limit(100)
    )
    if status:
        stmt = stmt.where(Order.status == status)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.patch("/orders/{order_id}/status", response_model=OrderOut)
async def admin_update_order_status(
    order_id: UUID,
    data: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    try:
        order = await update_order_status(order_id, data.status, db, admin.id, data.note)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return order


@router.get("/customers", response_model=List)
async def list_customers(
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    result = await db.execute(
        select(User).where(User.role == "customer").order_by(User.created_at.desc()).limit(100)
    )
    return [
        {
            "id": str(u.id), "email": u.email, "full_name": u.full_name,
            "loyalty_points": u.loyalty_points, "created_at": u.created_at.isoformat(),
        }
        for u in result.scalars().all()
    ]


@router.get("/sales")
async def sales_data(
    period: str = "today",
    db: AsyncSession = Depends(get_db),
    admin=Depends(require_admin),
):
    from datetime import date, timedelta, timezone
    now = datetime.now(timezone.utc)

    if period == "today":
        start = datetime.combine(date.today(), datetime.min.time()).replace(tzinfo=timezone.utc)
    elif period == "week":
        start = now - timedelta(days=7)
    else:  # month
        start = now - timedelta(days=30)

    # Revenue & orders for period
    rev_result = await db.execute(
        select(func.coalesce(func.sum(Order.total), 0), func.count(Order.id))
        .where(Order.created_at >= start)
        .where(Order.status.in_([OrderStatus.delivered, OrderStatus.out_for_delivery,
                                  OrderStatus.ready, OrderStatus.confirmed, OrderStatus.preparing]))
    )
    period_revenue, period_orders = rev_result.one()

    # Avg order value
    avg_val = float(period_revenue) / period_orders if period_orders else 0

    # Total customers
    cust_result = await db.execute(select(func.count(User.id)).where(User.role == "customer"))
    total_customers = cust_result.scalar()

    # New customers in period
    new_cust_result = await db.execute(
        select(func.count(User.id))
        .where(User.role == "customer")
        .where(User.created_at >= start)
    )
    new_customers = new_cust_result.scalar()

    # Revenue timeline (hourly for today, daily for week/month)
    if period == "today":
        timeline_result = await db.execute(
            select(
                extract("hour", Order.created_at).label("bucket"),
                func.coalesce(func.sum(Order.total), 0).label("revenue"),
                func.count(Order.id).label("orders"),
            )
            .where(Order.created_at >= start)
            .where(Order.status != OrderStatus.cancelled)
            .group_by(extract("hour", Order.created_at))
            .order_by(extract("hour", Order.created_at))
        )
        timeline = [{"bucket": str(int(r.bucket)) + ":00", "revenue": float(r.revenue), "orders": int(r.orders)}
                    for r in timeline_result.all()]
    else:
        timeline_result = await db.execute(
            select(
                func.date_trunc("day", Order.created_at).label("bucket"),
                func.coalesce(func.sum(Order.total), 0).label("revenue"),
                func.count(Order.id).label("orders"),
            )
            .where(Order.created_at >= start)
            .where(Order.status != OrderStatus.cancelled)
            .group_by(func.date_trunc("day", Order.created_at))
            .order_by(func.date_trunc("day", Order.created_at))
        )
        timeline = [{"bucket": r.bucket.strftime("%b %d"), "revenue": float(r.revenue), "orders": int(r.orders)}
                    for r in timeline_result.all()]

    # Status breakdown
    status_result = await db.execute(
        select(Order.status, func.count(Order.id).label("cnt"))
        .where(Order.created_at >= start)
        .group_by(Order.status)
    )
    status_breakdown = {str(r.status.value): r.cnt for r in status_result.all()}

    # Top items
    top_items_result = await db.execute(
        select(
            MenuItem.name, MenuItem.image_emoji,
            func.sum(OrderItem.quantity).label("order_count"),
            func.sum(OrderItem.subtotal).label("revenue"),
        )
        .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.created_at >= start)
        .where(Order.status != OrderStatus.cancelled)
        .group_by(MenuItem.id, MenuItem.name, MenuItem.image_emoji)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(8)
    )
    top_items = [{"name": r.name, "image_emoji": r.image_emoji,
                  "order_count": int(r.order_count), "revenue": float(r.revenue)}
                 for r in top_items_result.all()]

    # Category breakdown
    from backend.models.models import Category
    cat_result = await db.execute(
        select(
            Category.name,
            func.sum(OrderItem.quantity).label("order_count"),
            func.sum(OrderItem.subtotal).label("revenue"),
        )
        .join(MenuItem, MenuItem.category_id == Category.id)
        .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .join(Order, Order.id == OrderItem.order_id)
        .where(Order.created_at >= start)
        .where(Order.status != OrderStatus.cancelled)
        .group_by(Category.id, Category.name)
        .order_by(func.sum(OrderItem.subtotal).desc())
    )
    categories = [{"name": r.name, "order_count": int(r.order_count), "revenue": float(r.revenue)}
                  for r in cat_result.all()]

    # Recent orders
    recent_result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .where(Order.created_at >= start)
        .order_by(Order.created_at.desc())
        .limit(15)
    )
    recent = recent_result.scalars().all()

    # All registered customers list
    all_customers_result = await db.execute(
        select(User).where(User.role == "customer").order_by(User.created_at.desc()).limit(200)
    )
    customers_list = [
        {"id": str(u.id), "email": u.email, "full_name": u.full_name,
         "loyalty_points": u.loyalty_points, "created_at": u.created_at.isoformat(),
         "orders_count": 0}
        for u in all_customers_result.scalars().all()
    ]

    return {
        "period_revenue": float(period_revenue),
        "period_orders": period_orders,
        "avg_order_value": round(avg_val, 2),
        "total_customers": total_customers,
        "new_customers": new_customers,
        "timeline": timeline,
        "status_breakdown": status_breakdown,
        "top_items": top_items,
        "categories": categories,
        "recent_orders": [OrderOut.model_validate(o) for o in recent],
        "customers_list": customers_list,
    }
