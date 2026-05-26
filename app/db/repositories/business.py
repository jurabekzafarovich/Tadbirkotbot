from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.db.models.business import BusinessUnit, UserBusinessAccess
from app.db.repositories.base import GenericRepository


class BusinessUnitRepository(GenericRepository[BusinessUnit]):
    model = BusinessUnit

    async def get_paginated(self, offset: int, limit: int, type_: str | None = None, owner_id: int | None = None) -> list[BusinessUnit]:
        stmt = (
            select(BusinessUnit)
            .order_by(BusinessUnit.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if type_:
            stmt = stmt.where(BusinessUnit.type == type_)
        if owner_id is not None:
            stmt = stmt.where(BusinessUnit.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_by_type(self, type_: str, owner_id: int | None = None) -> list[BusinessUnit]:
        stmt = select(BusinessUnit).where(BusinessUnit.type == type_).order_by(BusinessUnit.name)
        if owner_id is not None:
            stmt = stmt.where(BusinessUnit.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_active(self, type_: str | None = None, owner_id: int | None = None) -> list[BusinessUnit]:
        stmt = select(BusinessUnit).where(BusinessUnit.is_active == True)  # noqa: E712
        if type_:
            stmt = stmt.where(BusinessUnit.type == type_)
        if owner_id is not None:
            stmt = stmt.where(BusinessUnit.owner_id == owner_id)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_owner_units(self, owner_id: int) -> list[BusinessUnit]:
        stmt = (
            select(BusinessUnit)
            .where(BusinessUnit.owner_id == owner_id)
            .where(BusinessUnit.is_active == True)  # noqa: E712
            .order_by(BusinessUnit.type, BusinessUnit.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class AccessRepository(GenericRepository[UserBusinessAccess]):
    model = UserBusinessAccess

    async def has_access(self, user_id: int, unit_id: int) -> bool:
        stmt = (
            select(UserBusinessAccess)
            .where(UserBusinessAccess.user_id == user_id)
            .where(UserBusinessAccess.business_unit_id == unit_id)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def get_user_units(self, user_id: int) -> list[BusinessUnit]:
        stmt = (
            select(BusinessUnit)
            .join(UserBusinessAccess, UserBusinessAccess.business_unit_id == BusinessUnit.id)
            .where(UserBusinessAccess.user_id == user_id)
            .where(BusinessUnit.is_active == True)
            .order_by(BusinessUnit.name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_unit_users(self, unit_id: int) -> list[UserBusinessAccess]:
        stmt = (
            select(UserBusinessAccess)
            .where(UserBusinessAccess.business_unit_id == unit_id)
            .options(selectinload(UserBusinessAccess.user))
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def revoke(self, user_id: int, unit_id: int) -> None:
        from sqlalchemy import delete
        stmt = (
            delete(UserBusinessAccess)
            .where(UserBusinessAccess.user_id == user_id)
            .where(UserBusinessAccess.business_unit_id == unit_id)
        )
        await self.session.execute(stmt)


def get_business_repo(session: AsyncSession) -> BusinessUnitRepository:
    return BusinessUnitRepository(session)


def get_access_repo(session: AsyncSession) -> AccessRepository:
    return AccessRepository(session)
