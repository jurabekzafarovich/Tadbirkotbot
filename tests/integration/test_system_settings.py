import pytest
from app.services.settings_service import SettingsService
from app.core.constants import DEFAULT_BIG_EXPENSE_LIMIT, DEFAULT_DAILY_SUMMARY_HOUR


@pytest.mark.asyncio
async def test_default_settings(session):
    svc = SettingsService(session)
    s = await svc.get()
    assert s.big_expense_limit == DEFAULT_BIG_EXPENSE_LIMIT
    assert s.daily_summary_hour == DEFAULT_DAILY_SUMMARY_HOUR
    assert s.id == 1


@pytest.mark.asyncio
async def test_update_expense_limit(session):
    svc = SettingsService(session)
    updated = await svc.update_expense_limit(10_000_000)
    assert updated.big_expense_limit == 10_000_000


@pytest.mark.asyncio
async def test_update_summary_hour(session):
    svc = SettingsService(session)
    updated = await svc.update_summary_hour(20)
    assert updated.daily_summary_hour == 20
