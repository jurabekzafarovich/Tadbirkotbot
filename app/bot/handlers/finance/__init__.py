from aiogram import Router
from .stats import router as stats_router

router = Router()
router.include_router(stats_router)
