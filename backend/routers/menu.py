from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List, Optional
from uuid import UUID

from backend.database import get_db
from backend.models.models import MenuItem, Category
from backend.schemas.schemas import MenuItemOut, MenuItemCreate, MenuItemUpdate, CategoryOut
from backend.routers.auth import require_admin

router = APIRouter(prefix="/api/menu", tags=["menu"])


@router.get("/categories", response_model=List[CategoryOut])
async def list_categories(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Category).where(Category.is_active == True).order_by(Category.sort_order)
    )
    return result.scalars().all()


@router.get("", response_model=List[MenuItemOut])
async def list_menu(
    category: Optional[str] = Query(None, description="Filter by category slug"),
    featured: Optional[bool] = Query(None),
    vegetarian: Optional[bool] = Query(None),
    vegan: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(MenuItem)
        .options(selectinload(MenuItem.category))
        .where(MenuItem.is_available == True)
        .order_by(MenuItem.sort_order, MenuItem.name)
    )

    if category:
        stmt = stmt.join(Category).where(Category.slug == category)
    if featured is not None:
        stmt = stmt.where(MenuItem.is_featured == featured)
    if vegetarian:
        stmt = stmt.where(MenuItem.is_vegetarian == True)
    if vegan:
        stmt = stmt.where(MenuItem.is_vegan == True)
    if search:
        stmt = stmt.where(MenuItem.name.ilike(f"%{search}%"))

    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{item_id}", response_model=MenuItemOut)
async def get_menu_item(item_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(MenuItem).options(selectinload(MenuItem.category)).where(MenuItem.id == item_id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return item


@router.post("", response_model=MenuItemOut, status_code=201, dependencies=[Depends(require_admin)])
async def create_menu_item(data: MenuItemCreate, db: AsyncSession = Depends(get_db)):
    item = MenuItem(**data.model_dump())
    db.add(item)
    await db.flush()
    await db.refresh(item, ["category"])
    return item


@router.patch("/{item_id}", response_model=MenuItemOut, dependencies=[Depends(require_admin)])
async def update_menu_item(item_id: UUID, data: MenuItemUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(MenuItem).where(MenuItem.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(item, field, value)

    await db.flush()
    await db.refresh(item, ["category"])
    return item


@router.delete("/{item_id}", status_code=204, dependencies=[Depends(require_admin)])
async def delete_menu_item(item_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(MenuItem).where(MenuItem.id == item_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    item.is_available = False   # soft delete
    await db.flush()


@router.get("/popular", response_model=List[MenuItemOut])
async def popular_items(
    limit: int = Query(8, ge=1, le=20),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns menu items ranked by total quantity ordered.
    Falls back to featured items if no orders exist yet.
    """
    from sqlalchemy import func
    from backend.models.models import OrderItem, Order, OrderStatus

    # Try real order data first
    result = await db.execute(
        select(MenuItem, func.coalesce(func.sum(OrderItem.quantity), 0).label("total_ordered"))
        .outerjoin(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .outerjoin(
            Order,
            (Order.id == OrderItem.order_id) &
            (Order.status != OrderStatus.cancelled)
        )
        .where(MenuItem.is_available == True)
        .group_by(MenuItem.id)
        .order_by(func.coalesce(func.sum(OrderItem.quantity), 0).desc(), MenuItem.is_featured.desc(), MenuItem.sort_order)
        .options(selectinload(MenuItem.category))
        .limit(limit)
    )
    items = result.all()
    return [row[0] for row in items]
