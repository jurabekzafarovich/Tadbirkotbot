import pytest
from app.core.constants import Role, BusinessType
from app.core.exceptions import DuplicateAccessError
from app.db.repositories.user import get_user_repo
from app.db.repositories.business import get_business_repo, get_access_repo
from app.services.business_service import BusinessService, CreateUnitDTO


@pytest.mark.asyncio
async def test_grant_access_to_unit(session):
    user_repo = get_user_repo(session)
    owner = await user_repo.create(telegram_id=555001, full_name="Owner", role=Role.OWNER)
    manager = await user_repo.create(telegram_id=555002, full_name="Manager", role=Role.MANAGER)

    svc = BusinessService(session)
    unit = await svc.create_unit(CreateUnitDTO(type=BusinessType.SHOP, name="Test Do'kon"))
    access = await svc.grant_access(user_id=manager.id, unit_id=unit.id, granted_by=owner.id)

    assert access.user_id == manager.id
    assert access.business_unit_id == unit.id

    has = await get_access_repo(session).has_access(manager.id, unit.id)
    assert has is True


@pytest.mark.asyncio
async def test_duplicate_access_raises(session):
    user_repo = get_user_repo(session)
    owner = await user_repo.create(telegram_id=666001, full_name="Owner", role=Role.OWNER)
    manager = await user_repo.create(telegram_id=666002, full_name="Manager", role=Role.MANAGER)

    svc = BusinessService(session)
    unit = await svc.create_unit(CreateUnitDTO(type=BusinessType.SHOP, name="Shop2"))
    await svc.grant_access(user_id=manager.id, unit_id=unit.id, granted_by=owner.id)

    with pytest.raises(DuplicateAccessError):
        await svc.grant_access(user_id=manager.id, unit_id=unit.id, granted_by=owner.id)


@pytest.mark.asyncio
async def test_revoke_access(session):
    user_repo = get_user_repo(session)
    owner = await user_repo.create(telegram_id=777001, full_name="Owner", role=Role.OWNER)
    manager = await user_repo.create(telegram_id=777002, full_name="Manager", role=Role.MANAGER)

    svc = BusinessService(session)
    unit = await svc.create_unit(CreateUnitDTO(type=BusinessType.RESTAURANT, name="Restoran"))
    await svc.grant_access(user_id=manager.id, unit_id=unit.id, granted_by=owner.id)
    await svc.revoke_access(user_id=manager.id, unit_id=unit.id)

    has = await get_access_repo(session).has_access(manager.id, unit.id)
    assert has is False
