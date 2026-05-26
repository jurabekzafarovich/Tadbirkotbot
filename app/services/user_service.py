import uuid
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.constants import INVITE_TOKEN_TTL_HOURS, Role
from app.core.exceptions import (
    InviteTokenExpiredError,
    InviteTokenUsedError,
    UserNotFoundError,
    UserBlockedError,
)
from app.db.models.user import User, InviteToken
from app.db.repositories.user import get_invite_repo, get_user_repo


class CreateUserDTO(BaseModel):
    full_name: str
    phone: str | None = None
    role: str = Role.MANAGER
    invited_by: int | None = None


class RegisterTadbirkorDTO(BaseModel):
    telegram_id: int
    full_name: str
    phone: str


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.user_repo = get_user_repo(session)
        self.invite_repo = get_invite_repo(session)

    async def get_or_none(self, telegram_id: int) -> User | None:
        return await self.user_repo.get_by_telegram_id(telegram_id)

    async def create_user(self, dto: CreateUserDTO) -> User:
        return await self.user_repo.create(
            full_name=dto.full_name,
            phone=dto.phone,
            role=dto.role,
            invited_by=dto.invited_by,
        )

    async def generate_invite(self, created_by: int, role: str) -> InviteToken:
        token = str(uuid.uuid4())
        expires_at = datetime.now(timezone.utc) + timedelta(hours=INVITE_TOKEN_TTL_HOURS)
        return await self.invite_repo.create(
            token=token,
            created_for_role=role,
            created_by=created_by,
            expires_at=expires_at,
        )

    async def use_invite(self, token: str, telegram_id: int, full_name: str, phone: str | None = None) -> User:
        invite = await self.invite_repo.get_by_token(token)
        if invite is None:
            raise UserNotFoundError("Invite token topilmadi")
        if invite.used_by is not None:
            raise InviteTokenUsedError("Bu token allaqachon ishlatilgan")
        if invite.expires_at < datetime.now(timezone.utc):
            raise InviteTokenExpiredError("Token muddati o'tib ketgan")

        user = await self.user_repo.create(
            telegram_id=telegram_id,
            full_name=full_name,
            phone=phone,
            role=invite.created_for_role,
            invited_by=invite.created_by,
        )
        await self.invite_repo.update(
            invite.id,
            used_by=user.id,
            used_at=datetime.now(timezone.utc),
        )
        return user

    async def block_user(self, user_id: int) -> User:
        updated = await self.user_repo.update(user_id, is_active=False)
        if updated is None:
            raise UserNotFoundError(f"User {user_id} topilmadi")
        return updated

    async def unblock_user(self, user_id: int) -> User:
        updated = await self.user_repo.update(user_id, is_active=True)
        if updated is None:
            raise UserNotFoundError(f"User {user_id} topilmadi")
        return updated

    async def change_role(self, user_id: int, new_role: str) -> User:
        updated = await self.user_repo.update(user_id, role=new_role)
        if updated is None:
            raise UserNotFoundError(f"User {user_id} topilmadi")
        return updated

    async def register_tadbirkor(self, dto: RegisterTadbirkorDTO) -> User:
        return await self.user_repo.create(
            telegram_id=dto.telegram_id,
            full_name=dto.full_name,
            phone=dto.phone,
            role=Role.TADBIRKOR,
            status="pending",
        )

    async def approve_tadbirkor(self, user_id: int) -> User:
        updated = await self.user_repo.update(user_id, status="active", is_active=True)
        if updated is None:
            raise UserNotFoundError(f"User {user_id} topilmadi")
        return updated

    async def reject_tadbirkor(self, user_id: int) -> User:
        updated = await self.user_repo.update(user_id, status="rejected", is_active=False)
        if updated is None:
            raise UserNotFoundError(f"User {user_id} topilmadi")
        return updated

    async def get_pending_tadbirkorlar(self) -> list[User]:
        return await self.user_repo.get_pending()

    async def get_users_paginated(self, page: int, role: str | None = None) -> tuple[list[User], int]:
        from app.core.constants import PAGE_SIZE
        from app.utils.pagination import get_offset
        offset = get_offset(page)
        users = await self.user_repo.get_paginated(offset, PAGE_SIZE, role=role)
        total = await self.user_repo.count(**{"role": role} if role else {})
        return users, total
