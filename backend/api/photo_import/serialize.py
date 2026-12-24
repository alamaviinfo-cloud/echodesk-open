"""The photo import's answers. Values are plain strings; the screen shows them as text, never as HTML. Page
bytes only through per-viewer links."""

from datetime import timedelta

from apps.photo_import.conf import settings
from apps.photo_import.models import DraftStatus
from apps.uploads import links

from . import fields as catalog
from . import review

PAGE_LINK = "photo_import_page"
PREVIEW_LINK = "photo_import_preview"


def round_out(round_) -> dict | None:
    if round_ is None:
        return None
    return {"id": str(round_.id), "name": round_.name, "code_prefix": round_.code_prefix}


def orphan_out(orphan) -> dict | None:
    return None if orphan is None else {"id": str(orphan.id), "file_number": orphan.file_number}


def page_out(page) -> dict:
    return {
        "id": str(page.id),
        "number": page.number,
        "width": page.width,
        "height": page.height,
        "url": links.mint(PAGE_LINK, page.id) if page.file else "",
        "preview_url": links.mint(PREVIEW_LINK, page.id) if page.preview else "",
    }


def _expires_at(draft):
    if draft.status == DraftStatus.APPROVED:
        return None
    return draft.created_at + timedelta(days=settings.retention_days)


def shows_pages(draft, caller) -> bool:
    """An approved draft's source scans only for the mode's narrowest sight; before approval the uploader's own."""
    if draft.status != DraftStatus.APPROVED:
        return True
    return caller is not None and caller.sees_sources(draft.mode)


def summary_out(draft, caller=None) -> dict:
    """One draft in the list. `pages` should be prefetched."""
    pages = list(draft.pages.all())
    first = pages[0] if pages and shows_pages(draft, caller) else None
    return {
        "id": str(draft.id),
        "upload_id": str(draft.upload_id),
        "mode": draft.mode,
        "status": draft.status,
        "error_code": draft.error_code or None,
        "page_count": len(pages),
        "group_count": len(draft.groups or []),
        "unsure_left": review.unsure_left(draft),
        "created_at": draft.created_at,
        "read_at": draft.read_at,
        "expires_at": _expires_at(draft),
        "round": round_out(draft.round) if draft.mode == "form" else None,
        "orphan": orphan_out(draft.orphan) if draft.mode == "document" else None,
        "doc_type": draft.doc_type,
        "preview_url": links.mint(PREVIEW_LINK, first.id) if first is not None and first.preview else "",
    }


def _field_out(kind: str, field: dict, sight: catalog.Sight) -> dict:
    definition = catalog.definition(kind, field["key"])
    sensitive = bool(definition and definition.sensitive)
    hidden = definition is None or not sight.sees(definition)
    return {
        "key": field["key"],
        "value": "" if hidden else field["value"],
        "page": field.get("page"),
        "box": field.get("box"),
        "unsure": bool(field.get("unsure")),
        "confirmed": bool(field.get("confirmed")),
        "edited": bool(field.get("edited")),
        "sensitive": sensitive,
        "hidden": hidden,
        # Also for a hidden field: nothing was read, so there is no value to tell about.
        "unread": review.unread(field),
    }


def detail_out(draft, caller, validation: dict | None) -> dict:
    sight = caller.sight(draft.mode)
    groups_validation = (validation or {}).get("groups", {})
    empty = {"errors": [], "warnings": [], "duplicate": None}
    return {
        **summary_out(draft, caller),
        "pages": [page_out(page) for page in draft.pages.all()] if shows_pages(draft, caller) else [],
        "matches_type": draft.matches_type,
        "groups": [
            {
                "id": group["id"],
                "kind": group["kind"],
                "fields": [_field_out(group["kind"], field, sight) for field in group["fields"]],
                "validation": groups_validation.get(group["id"], empty),
            }
            for group in draft.groups or []
        ],
        "validation": (validation or {}).get("draft", {"errors": [], "warnings": list(draft.notes or [])}),
        "status_rule": review.status_rule(draft.mode),
        "schema": catalog.schema_out(draft.mode, sight, draft.doc_type),
        "result": draft.result or None,
    }


def log_out(row) -> dict:
    return {
        "id": row.id,
        "at": row.at,
        "user": {"id": str(row.user.id), "name": row.user.full_name} if row.user else None,
        "action": row.action,
        "draft_id": str(row.draft_ref) if row.draft_ref else None,
        "mode": row.mode,
        "page_count": row.page_count,
        "page_sha256": list(row.page_sha256 or []),
        "model": row.model,
        "cost_usd": f"{row.cost_usd:.4f}" if row.cost_usd is not None else None,
        "outcome": row.outcome,
        "code": row.code,
    }
