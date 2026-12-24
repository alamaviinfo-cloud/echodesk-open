"""Charity-scoped lookups shared by the orphan services (sync)."""

from contextlib import contextmanager

from fastapi import HTTPException

from apps.orphans.dates import charity_today
from apps.orphans.errors import OrphanError
from apps.orphans.models import OrphanFile

__all__ = ["charity_today", "domain", "file_qs", "get_file", "not_found"]


@contextmanager
def domain():
    """The services in `apps/orphans` raise `OrphanError(code, status)`; a route answers it as its HTTP error."""
    try:
        yield
    except OrphanError as refused:
        raise HTTPException(status_code=refused.status, detail=refused.code) from None


def not_found(what: str = "file") -> HTTPException:
    return HTTPException(status_code=404, detail=f"error.orphans.{what}_not_found")


def file_qs(charity):
    return OrphanFile.objects.filter(charity=charity).select_related("child", "household", "responsible_worker")


def get_file(charity, orphan_id, *, for_update: bool = False) -> OrphanFile:
    qs = file_qs(charity)
    if for_update:
        qs = OrphanFile.objects.filter(charity=charity).select_for_update(of=("self",))
    orphan = qs.filter(id=orphan_id).first()
    if orphan is None:
        raise not_found()
    return orphan
