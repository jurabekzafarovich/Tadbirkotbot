from aiogram import Router
from app.bot.handlers.common.start import router as start_router
from app.bot.handlers.common.profile import router as profile_router
from app.bot.handlers.common.errors import router as errors_router
from app.bot.handlers.common.registration import router as registration_router
from app.bot.handlers.common.slash_commands import router as slash_router

router = Router()
router.include_router(errors_router)
router.include_router(registration_router)
router.include_router(slash_router)
router.include_router(start_router)
router.include_router(profile_router)
