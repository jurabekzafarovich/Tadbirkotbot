from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.models.base import Base


class CarDetail(Base):
    """BusinessUnit (type='car') uchun qo'shimcha maydonlar."""
    __tablename__ = "car_details"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    business_unit_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"), unique=True)
    make: Mapped[str] = mapped_column(String(100))          # Chevrolet, Hyundai...
    model: Mapped[str] = mapped_column(String(100))
    year: Mapped[int] = mapped_column(Integer)
    plate_number: Mapped[str] = mapped_column(String(20), unique=True)
    vin: Mapped[str | None] = mapped_column(String(50), nullable=True)
    color: Mapped[str] = mapped_column(String(50))
    daily_rate: Mapped[int] = mapped_column(Integer, default=0)
    deposit_amount: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="free")  # free|rented|service|repair
    insurance_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    tech_inspection_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    current_mileage: Mapped[int] = mapped_column(Integer, default=0)

    contracts: Mapped[list["CarRentalContract"]] = relationship("CarRentalContract", back_populates="car")
    service_logs: Mapped[list["CarServiceLog"]] = relationship("CarServiceLog", back_populates="car")


class CarRentalContract(Base):
    __tablename__ = "car_rental_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    car_id: Mapped[int] = mapped_column(ForeignKey("car_details.id"))
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    daily_rate: Mapped[int] = mapped_column(Integer)
    deposit: Mapped[int] = mapped_column(Integer, default=0)
    total_expected: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|completed|cancelled
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    car: Mapped["CarDetail"] = relationship("CarDetail", back_populates="contracts")
    tenant: Mapped["Tenant"] = relationship("Tenant")  # type: ignore[name-defined]
    payments: Mapped[list["CarPayment"]] = relationship("CarPayment", back_populates="contract")
    conditions: Mapped[list["CarCondition"]] = relationship("CarCondition", back_populates="contract")


class CarPayment(Base):
    __tablename__ = "car_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("car_rental_contracts.id"))
    amount: Mapped[int] = mapped_column(Integer)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    method: Mapped[str] = mapped_column(String(20))         # cash|bank|card
    period_description: Mapped[str] = mapped_column(String(200), default="")
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    contract: Mapped["CarRentalContract"] = relationship("CarRentalContract", back_populates="payments")


class CarCondition(Base):
    __tablename__ = "car_conditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contract_id: Mapped[int] = mapped_column(ForeignKey("car_rental_contracts.id"))
    event_type: Mapped[str] = mapped_column(String(20))     # handover|return
    mileage: Mapped[int] = mapped_column(Integer, default=0)
    fuel_level: Mapped[int] = mapped_column(Integer, default=100)   # 0–100
    damages: Mapped[str | None] = mapped_column(Text, nullable=True)
    photos_json: Mapped[str] = mapped_column(Text, default="[]")    # JSON list of file_ids
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))

    contract: Mapped["CarRentalContract"] = relationship("CarRentalContract", back_populates="conditions")


class CarServiceLog(Base):
    __tablename__ = "car_service_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    car_id: Mapped[int] = mapped_column(ForeignKey("car_details.id"))
    type: Mapped[str] = mapped_column(String(30))           # oil|tires|brakes|annual|repair|other
    description: Mapped[str] = mapped_column(Text)
    cost: Mapped[int] = mapped_column(Integer, default=0)
    mileage_at: Mapped[int] = mapped_column(Integer, default=0)
    service_date: Mapped[date] = mapped_column(Date)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    car: Mapped["CarDetail"] = relationship("CarDetail", back_populates="service_logs")
