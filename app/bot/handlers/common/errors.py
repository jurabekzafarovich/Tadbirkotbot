from aiogram import Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import ErrorEvent
from app.core.logger import logger

router = Router()


@router.errors()
async def global_error_handler(event: ErrorEvent) -> bool:
    exc = event.exception
    if isinstance(exc, TelegramBadRequest) and "message is not modified" in str(exc):
        # Bir xil tugmani ikki marta bossangiz — shunchaki e'tiborsiz qoldiramiz
        return True
    logger.error(
        "unhandled_error",
        error=str(exc),
        update_id=event.update.update_id if event.update else None,
    )
    return False
