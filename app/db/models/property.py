from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.models.base import Base


class PropertyDetail(Base):
    """BusinessUnit (type='property') uchun qo'shimcha maydonlar."""
    __tablename__ = "property_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_unit_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"), unique=True)
    rooms: Mapped[int] = mapped_column(Integer, default=1)
    area_m2: Mapped[float] = mapped_column(Float, default=0.0)
    monthly_rent: Mapped[int] = mapped_column(Integer, default=0)
    deposit_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="free")  # free|rented|maintenance


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone_encrypted: Mapped[bytes] = mapped_column(LargeBinary)
    passport_encrypted: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    contracts: Mapped[list["RentalContract"]] = relationship("RentalContract", back_populates="tenant")


class RentalContract(Base):
    __tablename__ = "rental_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    monthly_rent: Mapped[int] = mapped_column(Integer)
    deposit: Mapped[int] = mapped_column(Integer, default=0)
    payment_day: Mapped[int] = mapped_column(Integer, default=1)  # 1–28
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|completed|cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    tenant: Mapped[Tenant] = relationship("Tenant", back_populates="contracts")
    payments: Mapped[list["RentPayment"]] = relationship("RentPayment", back_populates="contract")


class RentPayment(Base):
    __tablename__ = "rent_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("rental_contracts.id"))
    period_month: Mapped[date] = mapped_column(Date)  # har oyning 1-kuni
    amount: Mapped[int] = mapped_column(Integer)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    method: Mapped[str] = mapped_column(String(20))  # cash|bank|card
    notes: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    contract: Mapped[RentalContract] = relationship("RentalContract", back_populates="payments")


class UtilityBill(Base):
    __tablename__ = "utility_bills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    type: Mapped[str] = mapped_column(String(20))  # gas|electricity|water|internet|other
    amount: Mapped[int] = mapped_column(Integer)
    period_month: Mapped[date] = mapped_column(Date)
    paid_by: Mapped[str] = mapped_column(String(10))  # tenant|owner
    paid: Mapped[bool] = mapped_column(Boolean, default=False)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class MaintenanceRequest(Base):
    __tablename__ = "maintenance_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open|in_progress|done
    estimated_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
