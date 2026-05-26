from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery
from app.db.models.user import User
from app.core.constants import Role


class RoleFilter(BaseFilter):
    def __init__(self, *roles: str) -> None:
        self.roles = set(roles)

    async def __call__(self, event: Message | CallbackQuery, user: User | None = None) -> bool:
        if user is None:
            return False
        return user.role in self.roles


class SuperAdminFilter(RoleFilter):
    def __init__(self) -> None:
        super().__init__(Role.SUPER_ADMIN)


class TadbirkorFilter(RoleFilter):
    def __init__(self) -> None:
        super().__init__(Role.TADBIRKOR)


class TadbirkorOrSuperAdminFilter(RoleFilter):
    def __init__(self) -> None:
        super().__init__(Role.TADBIRKOR, Role.SUPER_ADMIN)


# Backward compat alias
OwnerFilter = SuperAdminFilter
