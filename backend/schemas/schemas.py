from pydantic import BaseModel, EmailStr, field_validator
from typing import List, Optional
from datetime import datetime
from uuid import UUID
from backend.models.models import OrderStatus, UserRole, PaymentStatus, OfferType


# ── Auth ───────────────────────────────────────────────────
class UserRegister(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str]
    role: UserRole
    loyalty_points: int
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Address ────────────────────────────────────────────────
class AddressCreate(BaseModel):
    label: str = "Home"
    line1: str
    line2: Optional[str] = None
    city: str
    postcode: str
    is_default: bool = False


class AddressOut(AddressCreate):
    id: UUID
    user_id: UUID
    model_config = {"from_attributes": True}


# ── Menu ───────────────────────────────────────────────────
class CategoryOut(BaseModel):
    id: int
    name: str
    slug: str
    icon: Optional[str]
    model_config = {"from_attributes": True}


class MenuItemOut(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    price: float
    image_emoji: Optional[str]
    image_url: Optional[str]
    is_vegetarian: bool
    is_vegan: bool
    is_gluten_free: bool
    allergens: Optional[List[str]]
    calories: Optional[int]
    prep_time_mins: int
    is_available: bool
    is_featured: bool
    category: Optional[CategoryOut]
    model_config = {"from_attributes": True}


class MenuItemCreate(BaseModel):
    category_id: Optional[int] = None
    name: str
    description: Optional[str] = None
    price: float
    image_emoji: Optional[str] = None
    is_vegetarian: bool = False
    is_vegan: bool = False
    is_gluten_free: bool = False
    allergens: Optional[List[str]] = []
    calories: Optional[int] = None
    prep_time_mins: int = 15
    is_featured: bool = False


class MenuItemUpdate(MenuItemCreate):
    name: Optional[str] = None
    price: Optional[float] = None
    is_available: Optional[bool] = None


# ── Orders ─────────────────────────────────────────────────
class OrderItemCreate(BaseModel):
    menu_item_id: UUID
    quantity: int
    special_req: Optional[str] = None

    @field_validator("quantity")
    @classmethod
    def quantity_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("Quantity must be at least 1")
        return v


class OrderCreate(BaseModel):
    items: List[OrderItemCreate]
    delivery_address_id: Optional[UUID] = None
    offer_code: Optional[str] = None
    special_instructions: Optional[str] = None


class OrderItemOut(BaseModel):
    id: UUID
    menu_item_id: Optional[UUID]
    name: str
    price: float
    quantity: int
    subtotal: float
    special_req: Optional[str]
    model_config = {"from_attributes": True}


class OrderStatusHistoryOut(BaseModel):
    status: OrderStatus
    note: Optional[str]
    created_at: datetime
    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: UUID
    order_number: str
    status: OrderStatus
    payment_status: PaymentStatus
    subtotal: float
    delivery_fee: float
    discount_amount: float
    total: float
    special_instructions: Optional[str]
    estimated_delivery_at: Optional[datetime]
    delivered_at: Optional[datetime]
    created_at: datetime
    items: List[OrderItemOut]
    history: List[OrderStatusHistoryOut]
    model_config = {"from_attributes": True}


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
    note: Optional[str] = None


# ── Offers ─────────────────────────────────────────────────
class OfferOut(BaseModel):
    id: UUID
    code: Optional[str]
    title: str
    description: Optional[str]
    offer_type: OfferType
    discount_value: Optional[float]
    min_order_value: float
    valid_until: Optional[datetime]
    model_config = {"from_attributes": True}


class ApplyOfferRequest(BaseModel):
    code: str
    subtotal: float


class ApplyOfferResponse(BaseModel):
    valid: bool
    discount_amount: float
    message: str
    offer: Optional[OfferOut]


# ── Chat ───────────────────────────────────────────────────
class ChatMessageIn(BaseModel):
    message: str
    session_id: Optional[UUID] = None


class ChatMessageOut(BaseModel):
    reply: str
    session_id: UUID


# ── Admin Dashboard ────────────────────────────────────────
class DashboardStats(BaseModel):
    today_revenue: float
    today_orders: int
    avg_order_value: float
    active_orders: int
    pending_orders: int
    weekly_revenue: float
    total_customers: int


class RevenueByHour(BaseModel):
    hour: int
    orders: int
    revenue: float


class TopMenuItem(BaseModel):
    name: str
    image_emoji: Optional[str]
    order_count: int
    revenue: float


class AdminDashboard(BaseModel):
    stats: DashboardStats
    recent_orders: List[OrderOut]
    revenue_by_hour: List[RevenueByHour]
    top_items: List[TopMenuItem]
