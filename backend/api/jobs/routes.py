from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends

from api.dependencies import is_admin
from api.jobs import services
from api.jobs.schemas import JobsOverviewOut

router = APIRouter(prefix="/platform", tags=["platform"])


@router.get("/jobs", response_model=JobsOverviewOut)
async def list_jobs(_user=Depends(is_admin)):
    """Scheduled jobs (schedule, last run, last error, lease) and task-queue counts. Read-only."""
    return await sync_to_async(services.jobs_overview_sync)()
