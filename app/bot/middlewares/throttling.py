import time
from collections.abc import Awaitable, Callable
from typing import Any
from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from app.core.constants import RATE_LIMIT_SECONDS

_last_request: dict[int, float] = {}


class ThrottlingMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or event.from_user is None:
            return await handler(event, data)

        uid = event.from_user.id
        now = time.monotonic()
        last = _last_request.get(uid, 0.0)

        if now - last < RATE_LIMIT_SECONDS:
            await event.answer("⏳ Juda tez yuborayapsiz. Biroz kuting.")
            return None

        _last_request[uid] = now
        return await handler(event, data)
