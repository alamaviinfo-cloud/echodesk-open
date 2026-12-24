"""The platform admin's view of the background jobs: `GET /platform/jobs` (see `apps.jobs`)."""

from api.jobs.routes import router

__all__ = ["router"]
