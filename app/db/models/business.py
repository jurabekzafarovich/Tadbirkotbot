from datetime import datetime
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.models.base import Base


class BusinessUnit(Base):
    __tablename__ = "business_units"
    __table_args__ = (
        CheckConstraint("type IN ('shop','restaurant','property','car')", name="ck_business_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    type: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user_accesses: Mapped[list["UserBusinessAccess"]] = relationship(
        "UserBusinessAccess", back_populates="business_unit"
    )


class UserBusinessAccess(Base):
    __tablename__ = "user_business_accesses"
    __table_args__ = (
        UniqueConstraint("user_id", "business_unit_id", name="uq_user_unit"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    business_unit_id: Mapped[int] = mapped_column(ForeignKey("business_units.id"))
    granted_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship("User", foreign_keys=[user_id], back_populates="business_accesses")  # type: ignore[name-defined]
    business_unit: Mapped[BusinessUnit] = relationship("BusinessUnit", back_populates="user_accesses")
    granter: Mapped["User"] = relationship("User", foreign_keys=[granted_by])  # type: ignore[name-defined]
