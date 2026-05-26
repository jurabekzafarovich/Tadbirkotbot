from aiogram import Router
from .settings import router as settings_router
from .my_businesses import router as my_businesses_router

router = Router()
router.include_router(settings_router)
router.include_router(my_businesses_router)
