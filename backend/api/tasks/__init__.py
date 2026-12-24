from fastapi import APIRouter

from .routes import board_router, label_router, my_router, notification_router, task_router

router = APIRouter()
router.include_router(board_router)
router.include_router(task_router)
router.include_router(label_router)
router.include_router(my_router)
router.include_router(notification_router)
