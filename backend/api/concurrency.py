"""Stale-save check: a save that carries the `updated_at` it started from is refused with 409 when someone else saved
the record since.

The app sends `If-Match: "<updated_at as the record's API answer gave it>"` on its edit forms. Without the header there is
no check. The answer is `409 {"detail": "error.conflict.stale", "current_updated_at": "<iso>"}`; the app then offers
"reload" or "save anyway" (the same save without `If-Match`).

The check runs before the service's write, so two saves landing within the same few milliseconds can still both pass; it
is meant for the human case, a form left open while a colleague edits.
"""

from datetime import datetime

from asgiref.sync import sync_to_async
from fastapi import Header, HTTPException, status
from fastapi.responses import JSONResponse

STALE = "error.conflict.stale"


class StaleRecord(Exception):
    """Someone saved the record after the client read it; answered as 409 by `stale_record_handler`."""

    def __init__(self, current: datetime):
        super().__init__(STALE)
        self.current = current


async def stale_record_handler(_request, exc: StaleRecord) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_409_CONFLICT,
        content={"detail": STALE, "current_updated_at": exc.current.isoformat().replace("+00:00", "Z")},
    )


def if_match_header(if_match: str | None = Header(default=None, alias="If-Match")) -> str | None:
    return if_match


def parse_version(value: str | None) -> datetime | None:
    """`W/"2030-01-02T10:00:00.123456Z"` / `"…"` / bare → an aware datetime; None when absent or unreadable."""
    if not value:
        return None
    text = value.strip()
    if text.startswith("W/"):
        text = text[2:]
    text = text.strip().strip('"')
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else None


async def ensure_unchanged(model, record_id, charity_id, if_match: str | None) -> None:
    """Raise 409 when `if_match` names an older `updated_at` than the stored one. A missing record passes (the
    route answers its own 404)."""
    if not if_match or if_match.strip() == "*":
        # `*` means "any current version" (RFC 9110), so it never conflicts.
        return
    expected = parse_version(if_match)
    if expected is None:
        # An unreadable version is the client's mistake, not a conflict; it must not pass silently either.
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="error.conflict.bad_version")
    current = await sync_to_async(_current_version)(model, record_id, charity_id)
    if current is not None and current != expected:
        raise StaleRecord(current)


def _current_version(model, record_id, charity_id):
    rows = model.objects.filter(id=record_id, charity_id=charity_id)
    if any(f.name == "is_deleted" for f in model._meta.get_fields()):
        # A record a colleague deleted is the route's 404, not a conflict to "reload".
        rows = rows.filter(is_deleted=False)
    return rows.values_list("updated_at", flat=True).first()
