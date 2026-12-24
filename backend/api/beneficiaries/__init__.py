from fastapi import APIRouter

from .routes import public_router
from .routes import router as beneficiaries_router

router = APIRouter()
router.include_router(beneficiaries_router)
router.include_router(public_router)

__all__ = ["router"]
