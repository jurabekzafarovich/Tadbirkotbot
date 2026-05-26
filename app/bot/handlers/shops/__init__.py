from aiogram import Router
from app.bot.handlers.shops.inventory import router as inventory_router
from app.bot.handlers.shops.sales import router as sales_router
from app.bot.handlers.shops.expenses import router as expenses_router
from app.bot.handlers.shops.reports import router as reports_router

router = Router()
router.include_router(inventory_router)
router.include_router(sales_router)
router.include_router(expenses_router)
router.include_router(reports_router)
