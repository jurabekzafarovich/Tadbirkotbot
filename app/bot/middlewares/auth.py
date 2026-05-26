from collections.abc import Awaitable, Callable
from typing import Any
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, User as TgUser
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.constants import Role
from app.db.repositories.user import get_user_repo


class AuthMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        session: AsyncSession = data["session"]
        from_user: TgUser | None = data.get("event_from_user")
        if from_user is None:
            return await handler(event, data)

        telegram_id = from_user.id
        user_repo = get_user_repo(session)

        # SUPER_ADMIN — .env dagi telegram ID
        if telegram_id == settings.owner_telegram_id:
            user = await user_repo.get_by_telegram_id(telegram_id)
            if user is None:
                user = await user_repo.create(
                    telegram_id=telegram_id,
                    full_name=from_user.full_name,
                    role=Role.SUPER_ADMIN,
                    status="active",
                )
                await session.commit()
            # Legacy: eski "owner" rolini SUPER_ADMIN ga yangilash
            elif user.role == "owner":
                await user_repo.update(user.id, role=Role.SUPER_ADMIN, status="active")
                await session.commit()
                user = await user_repo.get_by_telegram_id(telegram_id)
            data["user"] = user
            return await handler(event, data)

        user = await user_repo.get_by_telegram_id(telegram_id)

        if user is None:
            # /start orqali invite token bilan kelgan MANAGER uchun
            message_text = _get_message_text(data, event)
            if message_text.startswith("/start "):
                data["user"] = None
                data["invite_token"] = message_text.split(" ", 1)[1].strip()
                return await handler(event, data)
            # Ro'yxatdan o'tmagan — registration sahifasiga yo'naltir
            data["user"] = None
            return await handler(event, data)

        if user.status == "pending":
            if hasattr(event, "answer"):
                await event.answer(  # type: ignore[union-attr]
                    "⏳ Sizning ro'yxatingiz ko'rib chiqilmoqda.\n"
                    "Admin tasdiqlashini kuting."
                )
            elif hasattr(event, "message") and event.message:
                await event.message.answer(  # type: ignore[union-attr]
                    "⏳ Sizning ro'yxatingiz ko'rib chiqilmoqda.\n"
                    "Admin tasdiqlashini kuting."
                )
            return None

        if user.status == "rejected":
            if hasattr(event, "answer"):
                await event.answer("❌ Sizning arizangiz rad etildi.")  # type: ignore[union-attr]
            return None

        if not user.is_active:
            if hasattr(event, "answer"):
                await event.answer("🚫 Sizning hisobingiz bloklangan.")  # type: ignore[union-attr]
            return None

        data["user"] = user
        return await handler(event, data)


def _get_message_text(data: dict[str, Any], event: TelegramObject) -> str:
    raw = data.get("event_update")
    if raw and hasattr(raw, "message") and raw.message:
        return raw.message.text or ""
    if hasattr(event, "text"):
        return getattr(event, "text", "") or ""
    return ""
