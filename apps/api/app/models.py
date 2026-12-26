import json
from pathlib import Path
import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, MetaData, String, UniqueConstraint, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc)
def pk(): return mapped_column(String(36), primary_key=True, default=uid)
def fk(target, **kw): return mapped_column(ForeignKey(target), **{"index": True, **kw})
def stamp(**kw): return mapped_column(DateTime(timezone=True), **kw)

DISPLAY_NAMES = json.loads((Path(__file__).parent / "restaurant_display_names.json").read_text())

class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(column_0_label)s", "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s", "pk": "pk_%(table_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s"})

class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    is_active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = stamp(default=now)

class Profile(Base):
    __tablename__ = "user_profiles"
    __table_args__ = (CheckConstraint("diet in ('veg','jain','eggetarian','nonveg')", name="diet"),
                      CheckConstraint("default_budget >= 0", name="budget"))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    display_name: Mapped[str] = mapped_column(default="")
    nickname: Mapped[str | None]
    greeting_name_preference: Mapped[str] = mapped_column(default="display_name", server_default="display_name")
    address_line: Mapped[str] = mapped_column(default="")
    city: Mapped[str]
    latitude: Mapped[float | None]
    longitude: Mapped[float | None]
    diet: Mapped[str]
    allergens: Mapped[list] = mapped_column(JSON, default=list)
    default_budget: Mapped[int] = mapped_column(default=500)
    onboarded: Mapped[bool] = mapped_column(default=True, server_default=true())
    order_limit_amount: Mapped[int | None]  # hard cap on every order; None = off

class AuthToken(Base):
    __tablename__ = "auth_tokens"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    token_type: Mapped[str]
    expires_at: Mapped[datetime] = stamp()
    revoked_at: Mapped[datetime | None] = stamp()

class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    city: Mapped[str] = mapped_column(index=True)
    cuisine: Mapped[str]
    description: Mapped[str]
    lat: Mapped[float]
    lng: Mapped[float]
    rating: Mapped[float]
    open_hours: Mapped[str]
    is_open: Mapped[bool]
    price_band: Mapped[int]

    @property
    def display_name(self):
        """Customer-facing name. `name` stays the source name."""
        return DISPLAY_NAMES.get(self.id, self.name)

class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(primary_key=True)
    restaurant_id: Mapped[str] = fk("restaurants.id")
    name: Mapped[str]
    veg_type: Mapped[str]
    jain_friendly: Mapped[bool]
    spice_level: Mapped[int]
    allergens: Mapped[list] = mapped_column(JSON)
    price: Mapped[int] = mapped_column(index=True)
    prep_minutes: Mapped[int]
    rating: Mapped[float]

class CityCentroid(Base):
    __tablename__ = "city_centroids"
    city: Mapped[str] = mapped_column(primary_key=True)
    lat: Mapped[float]
    lng: Mapped[float]

class Cart(Base):
    __tablename__ = "carts"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id", unique=True)
    restaurant_id: Mapped[str | None] = fk("restaurants.id")
    version: Mapped[int] = mapped_column(default=0)
    max_total: Mapped[int | None]  # budget sent by an external MCP client; see services/budget.py
    # Conversation whose budget applies to this cart. No FK: ownership is checked where it is read.
    conversation_id: Mapped[str | None] = mapped_column(String(36))

class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("cart_id", "dish_id"),
                      CheckConstraint("quantity between 1 and 20", name="quantity"))
    id: Mapped[str] = pk()
    cart_id: Mapped[str] = fk("carts.id")
    dish_id: Mapped[str] = fk("dishes.id")
    quantity: Mapped[int]
    unit_price_snapshot: Mapped[int]

class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("status in ('PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED','CANCELLED')", name="status"),)
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    restaurant_id: Mapped[str] = fk("restaurants.id")
    status: Mapped[str] = mapped_column(default="PLACED")
    subtotal: Mapped[int]
    address: Mapped[str]
    city: Mapped[str]
    eta_minutes: Mapped[int]
    created_at: Mapped[datetime] = stamp(default=now)
    status_updated_at: Mapped[datetime] = stamp(default=now)
    hidden_from_history_at: Mapped[datetime | None] = stamp(nullable=True)

class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[str] = pk()
    order_id: Mapped[str] = fk("orders.id")
    dish_id: Mapped[str] = fk("dishes.id")
    dish_name_snapshot: Mapped[str]
    quantity: Mapped[int]
    unit_price_snapshot: Mapped[int]

class OrderConfirmation(Base):
    __tablename__ = "order_confirmations"
    id: Mapped[str] = pk()
    confirmation_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[str] = fk("users.id")
    cart_id: Mapped[str] = fk("carts.id")
    cart_version: Mapped[int]
    cart_fingerprint: Mapped[str]
    total_amount: Mapped[int]
    expires_at: Mapped[datetime] = stamp()
    consumed_at: Mapped[datetime | None] = stamp()

class HighValueAck(Base):
    __tablename__ = "high_value_acknowledgements"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    cart_id: Mapped[str] = fk("carts.id")
    cart_version: Mapped[int]
    expires_at: Mapped[datetime] = stamp()
    consumed_at: Mapped[datetime | None] = stamp()

class StatusEvent(Base):
    __tablename__ = "order_status_events"
    id: Mapped[str] = pk()
    order_id: Mapped[str] = fk("orders.id")
    from_status: Mapped[str | None]
    to_status: Mapped[str]
    source: Mapped[str]
    created_at: Mapped[datetime] = stamp(default=now)

class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = fk("users.id")
    created_at: Mapped[datetime] = stamp(default=now)
    budget_limit: Mapped[int | None]  # "under ₹300" typed in this chat

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[str] = fk("conversations.id")
    role: Mapped[str]
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = stamp(default=now)
