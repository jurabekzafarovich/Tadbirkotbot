from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import BusinessUnitNotFoundError, DuplicateAccessError
from app.db.models.business import BusinessUnit, UserBusinessAccess
from app.db.repositories.business import get_access_repo, get_business_repo


class CreateUnitDTO(BaseModel):
    type: str
    name: str
    address: str | None = None
    owner_id: int | None = None


class BusinessService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.unit_repo = get_business_repo(session)
        self.access_repo = get_access_repo(session)

    async def create_unit(self, dto: CreateUnitDTO) -> BusinessUnit:
        return await self.unit_repo.create(type=dto.type, name=dto.name, address=dto.address, owner_id=dto.owner_id)

    async def archive_unit(self, unit_id: int) -> BusinessUnit:
        updated = await self.unit_repo.update(unit_id, is_active=False)
        if updated is None:
            raise BusinessUnitNotFoundError(f"Biznes nuqtasi {unit_id} topilmadi")
        return updated

    async def activate_unit(self, unit_id: int) -> BusinessUnit:
        updated = await self.unit_repo.update(unit_id, is_active=True)
        if updated is None:
            raise BusinessUnitNotFoundError(f"Biznes nuqtasi {unit_id} topilmadi")
        return updated

    async def update_unit(self, unit_id: int, **kwargs: str) -> BusinessUnit:
        updated = await self.unit_repo.update(unit_id, **kwargs)
        if updated is None:
            raise BusinessUnitNotFoundError(f"Biznes nuqtasi {unit_id} topilmadi")
        return updated

    async def grant_access(self, user_id: int, unit_id: int, granted_by: int) -> UserBusinessAccess:
        has = await self.access_repo.has_access(user_id, unit_id)
        if has:
            raise DuplicateAccessError(f"User {user_id} already has access to unit {unit_id}")
        return await self.access_repo.create(
            user_id=user_id,
            business_unit_id=unit_id,
            granted_by=granted_by,
        )

    async def revoke_access(self, user_id: int, unit_id: int) -> None:
        await self.access_repo.revoke(user_id, unit_id)

    async def get_user_units(self, user_id: int) -> list[BusinessUnit]:
        return await self.access_repo.get_user_units(user_id)

    async def get_unit_managers(self, unit_id: int) -> list[UserBusinessAccess]:
        return await self.access_repo.get_unit_users(unit_id)

    async def get_units_paginated(self, page: int, type_: str | None = None, owner_id: int | None = None) -> tuple[list[BusinessUnit], int]:
        from app.core.constants import PAGE_SIZE
        from app.utils.pagination import get_offset
        offset = get_offset(page)
        units = await self.unit_repo.get_paginated(offset, PAGE_SIZE, type_=type_, owner_id=owner_id)
        kwargs: dict = {}
        if type_:
            kwargs["type"] = type_
        if owner_id is not None:
            kwargs["owner_id"] = owner_id
        total = await self.unit_repo.count(**kwargs)
        return units, total

    async def get_owner_units(self, owner_id: int) -> list[BusinessUnit]:
        return await self.unit_repo.get_owner_units(owner_id)
