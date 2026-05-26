from aiogram import Router
from .cars import router as cars_router
from .contracts import router as contracts_router
from .payments import router as payments_router
from .conditions import router as conditions_router
from .service import router as service_router

router = Router()
router.include_router(cars_router)
router.include_router(contracts_router)
router.include_router(payments_router)
router.include_router(conditions_router)
router.include_router(service_router)
