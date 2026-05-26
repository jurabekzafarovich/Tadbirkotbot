from datetime import datetime
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.models.base import Base
from app.core.constants import Role


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int | None] = mapped_column(BigInteger, unique=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default=Role.MANAGER)
    status: Mapped[str] = mapped_column(String(20), default="active")  # pending|active|blocked
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    invited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    business_accesses: Mapped[list["UserBusinessAccess"]] = relationship(  # type: ignore[name-defined]
        "UserBusinessAccess", back_populates="user", foreign_keys="UserBusinessAccess.user_id"
    )
    invite_tokens: Mapped[list["InviteToken"]] = relationship(
        "InviteToken", back_populates="creator", foreign_keys="InviteToken.created_by"
    )


class InviteToken(Base):
    __tablename__ = "invite_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token: Mapped[str] = mapped_column(String(36), unique=True)
    created_for_role: Mapped[str] = mapped_column(String(20))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    used_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    creator: Mapped[User] = relationship("User", foreign_keys=[created_by], back_populates="invite_tokens")
    user: Mapped[User | None] = relationship("User", foreign_keys=[used_by])
