from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.user import User, InviteToken
from app.db.repositories.base import GenericRepository


class UserRepository(GenericRepository[User]):
    model = User

    async def get_by_telegram_id(self, telegram_id: int) -> User | None:
        stmt = select(User).where(User.telegram_id == telegram_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_role(self, role: str) -> list[User]:
        stmt = select(User).where(User.role == role).order_by(User.created_at.desc())
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_paginated(self, offset: int, limit: int, role: str | None = None, status: str | None = None) -> list[User]:
        stmt = select(User).order_by(User.created_at.desc()).offset(offset).limit(limit)
        if role:
            stmt = stmt.where(User.role == role)
        if status:
            stmt = stmt.where(User.status == status)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_pending(self) -> list[User]:
        stmt = select(User).where(User.status == "pending").order_by(User.created_at)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_invited_by(self, invited_by_id: int) -> list[User]:
        stmt = (
            select(User)
            .where(User.invited_by == invited_by_id)
            .order_by(User.created_at.desc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_tadbirkorlar(self) -> list[User]:
        from app.core.constants import Role
        stmt = (
            select(User)
            .where(User.role == Role.TADBIRKOR)
            .where(User.status == "active")
            .order_by(User.full_name)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())


class InviteTokenRepository(GenericRepository[InviteToken]):
    model = InviteToken

    async def get_valid_token(self, token: str) -> InviteToken | None:
        now = datetime.now(timezone.utc)
        stmt = (
            select(InviteToken)
            .where(InviteToken.token == token)
            .where(InviteToken.used_by.is_(None))
            .where(InviteToken.expires_at > now)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_token(self, token: str) -> InviteToken | None:
        stmt = select(InviteToken).where(InviteToken.token == token)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()


def get_user_repo(session: AsyncSession) -> UserRepository:
    return UserRepository(session)


def get_invite_repo(session: AsyncSession) -> InviteTokenRepository:
    return InviteTokenRepository(session)
