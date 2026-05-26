import pytest
from datetime import datetime, timedelta, timezone
from app.db.repositories.user import get_user_repo, get_invite_repo
from app.core.constants import Role
from app.services.user_service import UserService, CreateUserDTO


@pytest.mark.asyncio
async def test_invite_token_generated(session):
    repo = get_user_repo(session)
    owner = await repo.create(
        telegram_id=999999,
        full_name="Owner",
        role=Role.OWNER,
    )
    svc = UserService(session)
    invite = await svc.generate_invite(created_by=owner.id, role=Role.MANAGER)

    assert invite.token is not None
    assert len(invite.token) == 36
    assert invite.created_for_role == Role.MANAGER
    assert invite.used_by is None
    assert invite.expires_at > datetime.now(timezone.utc)


@pytest.mark.asyncio
async def test_invite_token_expires(session):
    invite_repo = get_invite_repo(session)
    user_repo = get_user_repo(session)
    owner = await user_repo.create(
        telegram_id=888888,
        full_name="Owner2",
        role=Role.OWNER,
    )
    expired = await invite_repo.create(
        token="expired-token-uuid-1234",
        created_for_role=Role.MANAGER,
        created_by=owner.id,
        expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
    )
    valid = await invite_repo.get_valid_token("expired-token-uuid-1234")
    assert valid is None


@pytest.mark.asyncio
async def test_use_invite_creates_user(session):
    user_repo = get_user_repo(session)
    owner = await user_repo.create(
        telegram_id=777777,
        full_name="Owner3",
        role=Role.OWNER,
    )
    svc = UserService(session)
    invite = await svc.generate_invite(created_by=owner.id, role=Role.MANAGER)

    new_user = await svc.use_invite(
        token=invite.token,
        telegram_id=123456789,
        full_name="New Manager",
        phone="+998901234567",
    )
    assert new_user.telegram_id == 123456789
    assert new_user.role == Role.MANAGER
    assert new_user.invited_by == owner.id
