"""`GET /api/v1/health`: for load balancers and container health checks. It needs no sign-in.

It checks that the database and the cache answer, and returns 503 when one does not. The answer holds no secrets, hosts,
error texts or counts.
"""

import logging
import uuid

from asgiref.sync import sync_to_async
from django.core.cache import caches
from django.core.cache.backends.dummy import DummyCache
from django.db import DatabaseError, connection
from fastapi import APIRouter
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

OK, ERROR, DISABLED = "ok", "error", "disabled"


def database_status() -> str:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        # Drop the broken connection so the next probe reconnects instead of failing forever.
        connection.close_if_unusable_or_obsolete()
        raise
    return OK


def cache_status() -> str:
    cache = caches["default"]
    if isinstance(cache, DummyCache):
        return DISABLED
    key = f"health:{uuid.uuid4().hex}"
    cache.set(key, "1", timeout=10)
    try:
        return OK if cache.get(key) == "1" else ERROR
    finally:
        cache.delete(key)


async def _probe(name: str, check) -> str:
    try:
        return await sync_to_async(check)()
    except Exception as exc:
        # The class name only: driver messages can carry hosts and user names.
        logger.warning("health check %s failed: %s", name, type(exc).__name__)
        return ERROR


@router.get("/health")
async def health():
    checks = {"database": await _probe("database", database_status), "cache": await _probe("cache", cache_status)}
    healthy = ERROR not in checks.values()
    return JSONResponse(
        status_code=200 if healthy else 503, content={"status": "ok" if healthy else "error", "checks": checks}
    )
