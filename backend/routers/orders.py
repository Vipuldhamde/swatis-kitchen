from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from typing import List, Dict
from uuid import UUID
import json
import asyncio

from backend.database import get_db
from backend.models.models import Order, OrderStatus, User
from backend.schemas.schemas import OrderCreate, OrderOut, OrderStatusUpdate
from backend.routers.auth import get_current_user, optional_user, require_admin
from backend.services.order_service import create_order, update_order_status

router = APIRouter(prefix="/api/orders", tags=["orders"])

# In-memory WebSocket connections: order_id → list of sockets
_connections: Dict[str, List[WebSocket]] = {}


@router.post("", response_model=OrderOut, status_code=201)
async def place_order(
    data: OrderCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(optional_user),
):
    try:
        order = await create_order(data, db, user)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    await _broadcast(str(order.id), {"event": "status_update", "status": order.status})
    return order


@router.get("/my", response_model=List[OrderOut])
async def my_orders(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .where(Order.user_id == user.id)
        .order_by(Order.created_at.desc())
        .limit(20)
    )
    return result.scalars().all()


@router.get("/{order_id}", response_model=OrderOut)
async def get_order(
    order_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(optional_user),
):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.history))
        .where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # Non-admin can only see their own orders
    if user and order.user_id and order.user_id != user.id and user.role.value == "customer":
        raise HTTPException(status_code=403, detail="Access denied")

    return order


@router.patch("/{order_id}/status", response_model=OrderOut)
async def update_status(
    order_id: UUID,
    data: OrderStatusUpdate,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
):
    try:
        order = await update_order_status(order_id, data.status, db, admin.id, data.note)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    # Notify connected WebSocket clients
    await _broadcast(str(order_id), {
        "event": "status_update",
        "status": order.status,
        "note": data.note,
    })
    return order


# ── WebSocket: real-time order tracking ───────────────────
@router.websocket("/ws/{order_id}")
async def order_tracking_ws(websocket: WebSocket, order_id: str):
    await websocket.accept()

    if order_id not in _connections:
        _connections[order_id] = []
    _connections[order_id].append(websocket)

    try:
        await websocket.send_json({"event": "connected", "order_id": order_id})
        while True:
            # Keep connection alive with ping
            await asyncio.sleep(30)
            await websocket.send_json({"event": "ping"})
    except WebSocketDisconnect:
        _connections[order_id].remove(websocket)
        if not _connections[order_id]:
            del _connections[order_id]


async def _broadcast(order_id: str, message: dict):
    sockets = _connections.get(order_id, [])
    dead = []
    for ws in sockets:
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        sockets.remove(ws)
