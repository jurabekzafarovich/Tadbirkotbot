from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.settings import SystemSettings
from app.db.repositories.base import GenericRepository
from app.core.constants import DEFAULT_BIG_EXPENSE_LIMIT, DEFAULT_DAILY_SUMMARY_HOUR, DEFAULT_QUIET_START, DEFAULT_QUIET_END


class SettingsRepository(GenericRepository[SystemSettings]):
    model = SystemSettings

    async def get_settings(self) -> SystemSettings:
        stmt = select(SystemSettings).where(SystemSettings.id == 1)
        result = await self.session.execute(stmt)
        settings = result.scalar_one_or_none()
        if settings is None:
            settings = await self.create(
                id=1,
                big_expense_limit=DEFAULT_BIG_EXPENSE_LIMIT,
                daily_summary_hour=DEFAULT_DAILY_SUMMARY_HOUR,
                quiet_start=DEFAULT_QUIET_START,
                quiet_end=DEFAULT_QUIET_END,
            )
        return settings

    async def update_settings(self, **kwargs: int) -> SystemSettings:
        settings = await self.get_settings()
        return await self.update(settings.id, **kwargs)  # type: ignore[return-value]


def get_settings_repo(session: AsyncSession) -> SettingsRepository:
    return SettingsRepository(session)
