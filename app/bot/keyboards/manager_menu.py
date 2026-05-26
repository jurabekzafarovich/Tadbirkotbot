from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.models.user import User
from app.db.repositories.business import get_access_repo, get_business_repo
from app.core.constants import BUSINESS_TYPE_ICONS, Role


async def build_manager_menu(user: User, session: AsyncSession) -> InlineKeyboardMarkup:
    if user.role == Role.TADBIRKOR:
        units = await get_business_repo(session).get_active(owner_id=user.id)
    else:
        units = await get_access_repo(session).get_user_units(user.id)

    buttons: list[list[InlineKeyboardButton]] = []
    for unit in units:
        icon = BUSINESS_TYPE_ICONS.get(unit.type, "🏢")
        buttons.append([
            InlineKeyboardButton(
                text=f"{icon} {unit.name}",
                callback_data=f"unit:dashboard:{unit.id}",
            )
        ])

    buttons.append([InlineKeyboardButton(text="👤 Profilim", callback_data="profile:view")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)
