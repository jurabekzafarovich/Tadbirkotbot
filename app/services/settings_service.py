from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.settings import SystemSettings
from app.db.repositories.settings import get_settings_repo


class SettingsService:
    def __init__(self, session: AsyncSession) -> None:
        self.repo = get_settings_repo(session)

    async def get(self) -> SystemSettings:
        return await self.repo.get_settings()

    async def update_expense_limit(self, amount: int) -> SystemSettings:
        return await self.repo.update_settings(big_expense_limit=amount)

    async def update_summary_hour(self, hour: int) -> SystemSettings:
        return await self.repo.update_settings(daily_summary_hour=hour)

    async def update_quiet_hours(self, start: int, end: int) -> SystemSettings:
        return await self.repo.update_settings(quiet_start=start, quiet_end=end)
