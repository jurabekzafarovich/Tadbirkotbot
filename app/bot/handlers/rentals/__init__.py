from aiogram import Router
from .properties import router as properties_router
from .contracts import router as contracts_router
from .utilities import router as utilities_router
from .maintenance import router as maintenance_router

router = Router()
router.include_router(properties_router)
router.include_router(contracts_router)
router.include_router(utilities_router)
router.include_router(maintenance_router)
