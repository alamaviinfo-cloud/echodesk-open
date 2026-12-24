from fastapi import APIRouter

from .public_routes import public_router
from .routes import router as staff_router

router = APIRouter()
router.include_router(staff_router)
router.include_router(public_router)

__all__ = ["router"]
