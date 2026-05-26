from aiogram import Bot
from app.core.logger import logger


class NotificationService:
    def __init__(self, bot: Bot) -> None:
        self.bot = bot

    async def send(self, chat_id: int, text: str, **kwargs: object) -> None:
        try:
            await self.bot.send_message(chat_id, text, parse_mode="HTML", **kwargs)
        except Exception as exc:
            logger.error("notification_failed", chat_id=chat_id, error=str(exc))

    async def notify_owner(self, owner_id: int, text: str, **kwargs: object) -> None:
        await self.send(owner_id, text, **kwargs)

    async def notify_many(self, user_ids: list[int], text: str, **kwargs: object) -> None:
        for uid in user_ids:
            await self.send(uid, text, **kwargs)
