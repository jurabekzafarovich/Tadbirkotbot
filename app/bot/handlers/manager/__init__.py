from aiogram import Router
from app.bot.handlers.manager.dashboard import router as dashboard_router

router = Router()
router.include_router(dashboard_router)
