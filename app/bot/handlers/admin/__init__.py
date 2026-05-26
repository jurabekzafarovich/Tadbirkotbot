from aiogram import Router
from app.bot.handlers.admin.users import router as users_router
from app.bot.handlers.admin.units import router as units_router
from app.bot.handlers.admin.settings import router as settings_router
from app.bot.handlers.admin.access_management import router as access_router
from app.bot.handlers.admin.tadbirkorlar import router as tadbirkorlar_router

router = Router()
router.include_router(tadbirkorlar_router)
router.include_router(users_router)
router.include_router(units_router)
router.include_router(settings_router)
router.include_router(access_router)
