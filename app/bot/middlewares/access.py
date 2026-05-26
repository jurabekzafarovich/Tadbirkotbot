from collections.abc import Awaitable, Callable
from typing import Any
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.constants import Role
from app.db.models.user import User
from app.db.repositories.business import get_access_repo, get_business_repo
from app.core.logger import logger


def _extract_unit_id(data: dict[str, Any]) -> int | None:
    raw = data.get("event_update")
    if raw and hasattr(raw, "callback_query") and raw.callback_query:
        cb_data: str = raw.callback_query.data or ""
        parts = cb_data.split(":")
        if len(parts) >= 3 and parts[0] == "unit" and parts[2].isdigit():
            return int(parts[2])
    return None


class AccessMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user: User | None = data.get("user")
        if user is None:
            return await handler(event, data)

        # SUPER_ADMIN — hamma joyga kiradi
        if user.role == Role.SUPER_ADMIN:
            return await handler(event, data)

        unit_id = _extract_unit_id(data)
        if unit_id is None:
            return await handler(event, data)

        session: AsyncSession = data["session"]

        # TADBIRKOR — o'z nuqtalariga kiradi
        if user.role == Role.TADBIRKOR:
            unit = await get_business_repo(session).get_by_id(unit_id)
            if unit and unit.owner_id == user.id:
                return await handler(event, data)
            # UserBusinessAccess orqali ham tekshir (ulashilgan)
            if await get_access_repo(session).has_access(user.id, unit_id):
                return await handler(event, data)
            await _deny(event, user, unit_id, session, data)
            return None

        # MANAGER — faqat biriktirilgan nuqtalar
        has = await get_access_repo(session).has_access(user.id, unit_id)
        if not has:
            logger.warning("access_denied", user_id=user.id, unit_id=unit_id)
            await _deny(event, user, unit_id, session, data)
            return None

        return await handler(event, data)


async def _deny(
    event: TelegramObject, user: User, unit_id: int,
    session: AsyncSession, data: dict[str, Any],
) -> None:
    from app.services.notification_service import NotificationService
    notif = NotificationService(data["bot"])
    unit = await get_business_repo(session).get_by_id(unit_id)
    unit_name = unit.name if unit else f"#{unit_id}"
    await notif.send(
        settings.owner_telegram_id,
        f"⚠️ <b>Ruxsatsiz kirish urinishi!</b>\n\n"
        f"👤 {user.full_name}\n"
        f"🏢 Nuqta: {unit_name}",
    )
    if hasattr(event, "answer"):
        await event.answer("🚫 Sizda bu nuqtaga kirish huquqi yo'q.", show_alert=True)  # type: ignore[union-attr]
