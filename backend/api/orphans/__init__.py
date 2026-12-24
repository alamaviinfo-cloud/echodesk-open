from fastapi import APIRouter

from .custom_field_routes import router as custom_field_router
from .import_routes import router as import_router
from .protection_routes import router as protection_router
from .routes import router as files_router
from .unlock import SECTION_LOCK
from .workflow_routes import router as workflow_router

# Every route is behind the section lock (`unlock.py`; the step-up routes pass).
router = APIRouter(dependencies=[SECTION_LOCK])
# The import, custom field, protection and workflow routes first: `/orphans/imports`, `/orphans/custom-fields`,
# `/orphans/protection`, `/orphans/waiting-list` must not be read as a file id.
router.include_router(import_router)
router.include_router(custom_field_router)
router.include_router(protection_router)
router.include_router(workflow_router)
router.include_router(files_router)

__all__ = ["router"]
