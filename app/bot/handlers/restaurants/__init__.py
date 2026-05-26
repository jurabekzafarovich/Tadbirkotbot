from aiogram import Router
from .setup import router as setup_router
from .menu import router as menu_router
from .ingredients import router as ingredients_router
from .orders import router as orders_router
from .shifts import router as shifts_router
from .reports import router as reports_router

router = Router()
router.include_router(setup_router)
router.include_router(menu_router)
router.include_router(ingredients_router)
router.include_router(orders_router)
router.include_router(shifts_router)
router.include_router(reports_router)
