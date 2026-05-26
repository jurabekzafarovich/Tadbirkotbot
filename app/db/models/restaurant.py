from datetime import datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.models.base import Base


class RestaurantDetail(Base):
    """BusinessUnit (type='restaurant') uchun qo'shimcha maydonlar."""
    __tablename__ = "restaurant_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_unit_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"), unique=True)
    cuisine_type: Mapped[str | None] = mapped_column(String(100), nullable=True)


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(100))
    price: Mapped[int] = mapped_column(Integer)
    cost_estimate: Mapped[int] = mapped_column(Integer, default=0)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)

    order_items: Mapped[list["OrderItem"]] = relationship("OrderItem", back_populates="menu_item")


class Ingredient(Base):
    __tablename__ = "restaurant_ingredients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(20))  # kg, litr, dona
    stock: Mapped[float] = mapped_column(Float, default=0.0)
    min_stock: Mapped[float] = mapped_column(Float, default=0.0)
    price_per_unit: Mapped[int] = mapped_column(Integer, default=0)


class RestaurantShift(Base):
    __tablename__ = "restaurant_shifts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    opened_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    opening_cash: Mapped[int] = mapped_column(Integer, default=0)
    closing_cash_actual: Mapped[int | None] = mapped_column(Integer, nullable=True)
    closing_card_actual: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cash_diff: Mapped[int | None] = mapped_column(Integer, nullable=True)

    orders: Mapped[list["Order"]] = relationship("Order", back_populates="shift")


class Order(Base):
    __tablename__ = "restaurant_orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    table_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="new")  # new|cooking|ready|paid|cancelled
    payment_method: Mapped[str | None] = mapped_column(String(20), nullable=True)
    total: Mapped[int] = mapped_column(Integer, default=0)
    shift_id: Mapped[int] = mapped_column(ForeignKey("restaurant_shifts.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    cancel_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    shift: Mapped[RestaurantShift] = relationship("RestaurantShift", back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship("OrderItem", back_populates="order")


class OrderItem(Base):
    __tablename__ = "restaurant_order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("restaurant_orders.id"))
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    price_at_order: Mapped[int] = mapped_column(Integer)

    order: Mapped[Order] = relationship("Order", back_populates="items")
    menu_item: Mapped[MenuItem] = relationship("MenuItem", back_populates="order_items")
