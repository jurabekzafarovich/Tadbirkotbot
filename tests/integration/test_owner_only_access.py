import pytest
from app.db.models.user import User
from app.core.constants import Role
from app.db.repositories.user import get_user_repo


@pytest.mark.asyncio
async def test_only_owner_has_owner_role(session):
    repo = get_user_repo(session)
    user = await repo.create(
        telegram_id=111111,
        full_name="Test Manager",
        role=Role.MANAGER,
    )
    assert user.role == Role.MANAGER
    assert user.role != Role.OWNER


@pytest.mark.asyncio
async def test_blocked_user_is_inactive(session):
    repo = get_user_repo(session)
    user = await repo.create(
        telegram_id=222222,
        full_name="Test User",
        role=Role.MANAGER,
        is_active=False,
    )
    assert not user.is_active
