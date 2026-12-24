from fastapi import APIRouter

from .age_routes import router as age_router
from .import_routes import router as import_router
from .routes import roles_router
from .routes import router as volunteer_router

router = APIRouter()
# Before the registry routes, so "/volunteers/import/…" never reads as a volunteer id.
router.include_router(import_router)
router.include_router(volunteer_router)
router.include_router(age_router)
router.include_router(roles_router)
