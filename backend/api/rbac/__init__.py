from fastapi import APIRouter

from .audit_routes import router as audit_router
from .routes import router as roles_router

router = APIRouter()
router.include_router(roles_router)
router.include_router(audit_router)
