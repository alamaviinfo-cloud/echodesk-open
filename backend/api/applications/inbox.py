"""The staff inbox: list, read, count and erase applications (sync)."""

from django.db.models import Count
from fastapi import HTTPException

from api.applications import serialize
from api.applications.access import KINDS, KindAccess
from apps.applications.models import ApplicationSubmission


def not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="error.applications.not_found")


def get_submission(charity, submission_id, access: KindAccess, action: str = "view") -> ApplicationSubmission:
    submission = serialize.submission_qs(charity).filter(id=submission_id).first()
    if submission is None:
        raise not_found()
    access.require(submission.kind, action)
    return submission


def list_sync(charity, access: KindAccess, filters: dict) -> dict:
    from api.applications.filters import Filters, page

    offset, limit = filters.pop("offset", 0), filters.pop("limit", 30)
    return page(charity, access, Filters(**filters), offset, limit)


def detail_sync(charity, access: KindAccess, submission_id) -> dict:
    return serialize.detail(get_submission(charity, submission_id, access), access)


def counts_sync(charity, access: KindAccess) -> dict:
    visible = access.kinds("view")
    rows = (
        ApplicationSubmission.objects.filter(charity=charity, kind__in=visible)
        .values("kind", "status")
        .annotate(n=Count("id"))
    )
    out: dict = {kind: None for kind in KINDS}
    for kind in visible:
        out[kind] = {status: 0 for status in ApplicationSubmission.Status.values}
    for r in rows:
        out[r["kind"]][r["status"]] = r["n"]
    return out


def delete_sync(charity, access: KindAccess, submission_id) -> None:
    """Erase the application itself; the record and its documents stay with the record."""
    get_submission(charity, submission_id, access, "delete").delete()
