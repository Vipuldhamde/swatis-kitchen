import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    String, Text, Boolean, Integer, Numeric, DateTime,
    ForeignKey, ARRAY, SmallInteger, func, Enum as SAEnum
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.database import Base
import enum


# ── Enums ──────────────────────────────────────────────────
class OrderStatus(str, enum.Enum):
    pending          = "pending"
    confirmed        = "confirmed"
    preparing        = "preparing"
    ready            = "ready"
    out_for_delivery = "out_for_delivery"
    delivered        = "delivered"
    cancelled        = "cancelled"


class UserRole(str, enum.Enum):
    customer      = "customer"
    admin         = "admin"
    kitchen_staff = "kitchen_staff"


class PaymentStatus(str, enum.Enum):
    pending  = "pending"
    paid     = "paid"
    refunded = "refunded"
    failed   = "failed"


class OfferType(str, enum.Enum):
    percentage    = "percentage"
    fixed         = "fixed"
    free_delivery = "free_delivery"
    bogo          = "bogo"


# SQLAlchemy Enum types with names matching PostgreSQL exactly
OrderStatusType  = SAEnum(OrderStatus,  name="order_status",   create_type=False)
UserRoleType     = SAEnum(UserRole,      name="user_role",      create_type=False)
PaymentStatusType= SAEnum(PaymentStatus, name="payment_status", create_type=False)
OfferTypeType    = SAEnum(OfferType,     name="offer_type",     create_type=False)


# ── Models ─────────────────────────────────────────────────
class User(Base):
    __tablename__ = "users"

    id:              Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email:           Mapped[str]           = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str]           = mapped_column(Text)
    full_name:       Mapped[str]           = mapped_column(String(255))
    phone:           Mapped[Optional[str]] = mapped_column(String(30))
    role:            Mapped[UserRole]      = mapped_column(UserRoleType, default=UserRole.customer)
    loyalty_points:  Mapped[int]           = mapped_column(Integer, default=0)
    is_active:       Mapped[bool]          = mapped_column(Boolean, default=True)
    created_at:      Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:      Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    orders:    Mapped[List["Order"]]   = relationship(back_populates="user")
    addresses: Mapped[List["Address"]] = relationship(back_populates="user")


class Address(Base):
    __tablename__ = "addresses"

    id:         Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:    Mapped[uuid.UUID]     = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    label:      Mapped[str]           = mapped_column(String(50), default="Home")
    line1:      Mapped[str]           = mapped_column(String(255))
    line2:      Mapped[Optional[str]] = mapped_column(String(255))
    city:       Mapped[str]           = mapped_column(String(100))
    postcode:   Mapped[str]           = mapped_column(String(20))
    is_default: Mapped[bool]          = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="addresses")


class Category(Base):
    __tablename__ = "categories"

    id:         Mapped[int]           = mapped_column(Integer, primary_key=True, autoincrement=True)
    name:       Mapped[str]           = mapped_column(String(100))
    slug:       Mapped[str]           = mapped_column(String(100), unique=True)
    icon:       Mapped[Optional[str]] = mapped_column(String(10))
    sort_order: Mapped[int]           = mapped_column(Integer, default=0)
    is_active:  Mapped[bool]          = mapped_column(Boolean, default=True)

    menu_items: Mapped[List["MenuItem"]] = relationship(back_populates="category")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id:             Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    category_id:    Mapped[Optional[int]] = mapped_column(ForeignKey("categories.id"))
    name:           Mapped[str]           = mapped_column(String(255))
    description:    Mapped[Optional[str]] = mapped_column(Text)
    price:          Mapped[float]         = mapped_column(Numeric(8, 2))
    image_emoji:    Mapped[Optional[str]] = mapped_column(String(10))
    image_url:      Mapped[Optional[str]] = mapped_column(String(500))
    is_vegetarian:  Mapped[bool]          = mapped_column(Boolean, default=False)
    is_vegan:       Mapped[bool]          = mapped_column(Boolean, default=False)
    is_gluten_free: Mapped[bool]          = mapped_column(Boolean, default=False)
    allergens:      Mapped[Optional[List[str]]] = mapped_column(ARRAY(String))
    calories:       Mapped[Optional[int]] = mapped_column(Integer)
    prep_time_mins: Mapped[int]           = mapped_column(Integer, default=15)
    is_available:   Mapped[bool]          = mapped_column(Boolean, default=True)
    is_featured:    Mapped[bool]          = mapped_column(Boolean, default=False)
    sort_order:     Mapped[int]           = mapped_column(Integer, default=0)
    created_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:     Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    category:    Mapped[Optional["Category"]]  = relationship(back_populates="menu_items")
    order_items: Mapped[List["OrderItem"]]      = relationship(back_populates="menu_item")


class Offer(Base):
    __tablename__ = "offers"

    id:              Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code:            Mapped[Optional[str]]   = mapped_column(String(50), unique=True)
    title:           Mapped[str]             = mapped_column(String(255))
    description:     Mapped[Optional[str]]   = mapped_column(Text)
    offer_type:      Mapped[OfferType]       = mapped_column(OfferTypeType)
    discount_value:  Mapped[Optional[float]] = mapped_column(Numeric(8, 2))
    min_order_value: Mapped[float]           = mapped_column(Numeric(8, 2), default=0)
    max_uses:        Mapped[Optional[int]]   = mapped_column(Integer)
    uses_count:      Mapped[int]             = mapped_column(Integer, default=0)
    valid_from:      Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())
    valid_until:     Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    is_active:       Mapped[bool]            = mapped_column(Boolean, default=True)
    created_at:      Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())


class Order(Base):
    __tablename__ = "orders"

    id:                    Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_number:          Mapped[str]             = mapped_column(String(20), unique=True)
    user_id:               Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    delivery_address_id:   Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("addresses.id"))
    status:                Mapped[OrderStatus]     = mapped_column(OrderStatusType, default=OrderStatus.pending)
    payment_status:        Mapped[PaymentStatus]   = mapped_column(PaymentStatusType, default=PaymentStatus.pending)
    subtotal:              Mapped[float]            = mapped_column(Numeric(8, 2))
    delivery_fee:          Mapped[float]            = mapped_column(Numeric(8, 2), default=0)
    discount_amount:       Mapped[float]            = mapped_column(Numeric(8, 2), default=0)
    total:                 Mapped[float]            = mapped_column(Numeric(8, 2))
    offer_id:              Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("offers.id"))
    special_instructions:  Mapped[Optional[str]]   = mapped_column(Text)
    estimated_ready_at:    Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    estimated_delivery_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    delivered_at:          Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at:            Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:            Mapped[datetime]         = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user:    Mapped[Optional["User"]]    = relationship(back_populates="orders")
    items:   Mapped[List["OrderItem"]]   = relationship(back_populates="order", cascade="all, delete-orphan")
    history: Mapped[List["OrderStatusHistory"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id:           Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id:     Mapped[uuid.UUID]     = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    menu_item_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("menu_items.id"))
    name:         Mapped[str]           = mapped_column(String(255))
    price:        Mapped[float]         = mapped_column(Numeric(8, 2))
    quantity:     Mapped[int]           = mapped_column(Integer)
    subtotal:     Mapped[float]         = mapped_column(Numeric(8, 2))
    special_req:  Mapped[Optional[str]] = mapped_column(Text)

    order:     Mapped["Order"]               = relationship(back_populates="items")
    menu_item: Mapped[Optional["MenuItem"]]  = relationship(back_populates="order_items")


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"

    id:         Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id:   Mapped[uuid.UUID]       = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    status:     Mapped[OrderStatus]     = mapped_column(OrderStatusType)
    note:       Mapped[Optional[str]]   = mapped_column(Text)
    changed_by: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())

    order: Mapped["Order"] = relationship(back_populates="history")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id:          Mapped[uuid.UUID]     = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id:     Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    session_key: Mapped[Optional[str]] = mapped_column(String(100))
    created_at:  Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at:  Mapped[datetime]      = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    messages: Mapped[List["ChatMessage"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id:         Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chat_sessions.id", ondelete="CASCADE"))
    role:       Mapped[str]       = mapped_column(String(20))
    content:    Mapped[str]       = mapped_column(Text)
    created_at: Mapped[datetime]  = mapped_column(DateTime(timezone=True), server_default=func.now())

    session: Mapped["ChatSession"] = relationship(back_populates="messages")


class Review(Base):
    __tablename__ = "reviews"

    id:         Mapped[uuid.UUID]       = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    order_id:   Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("orders.id"))
    user_id:    Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"))
    rating:     Mapped[Optional[int]]   = mapped_column(SmallInteger)
    comment:    Mapped[Optional[str]]   = mapped_column(Text)
    is_public:  Mapped[bool]            = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]        = mapped_column(DateTime(timezone=True), server_default=func.now())
