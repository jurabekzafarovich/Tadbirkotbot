from datetime import datetime
from sqlalchemy import DateTime, Integer, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db.models.base import Base
from app.core.constants import DEFAULT_BIG_EXPENSE_LIMIT, DEFAULT_DAILY_SUMMARY_HOUR, DEFAULT_QUIET_END, DEFAULT_QUIET_START


class SystemSettings(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    big_expense_limit: Mapped[int] = mapped_column(Integer, default=DEFAULT_BIG_EXPENSE_LIMIT)
    daily_summary_hour: Mapped[int] = mapped_column(Integer, default=DEFAULT_DAILY_SUMMARY_HOUR)
    quiet_start: Mapped[int] = mapped_column(Integer, default=DEFAULT_QUIET_START)
    quiet_end: Mapped[int] = mapped_column(Integer, default=DEFAULT_QUIET_END)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
