"""The photo import's access log: one content-free row per send, opening, approval, rejection, deletion and purge."""

from decimal import Decimal

from .models import PhotoImportAccessLog

Action = PhotoImportAccessLog.Action


def write(
    charity_id,
    action: str,
    *,
    user_id=None,
    draft=None,
    page_hashes: list[str] | None = None,
    model: str = "",
    cost_usd: Decimal | None = None,
    outcome: str = "",
    code: str = "",
) -> PhotoImportAccessLog:
    hashes = list(page_hashes or [])
    return PhotoImportAccessLog.objects.create(
        charity_id=charity_id,
        user_id=user_id,
        user_ref=user_id,
        draft_ref=getattr(draft, "pk", None),
        action=action,
        mode=getattr(draft, "mode", "") or "",
        page_count=len(hashes) if page_hashes is not None else 0,
        page_sha256=hashes,
        model=(model or "")[:80],
        cost_usd=cost_usd,
        outcome=outcome,
        code=(code or "")[:80],
    )


def page_hashes(draft) -> list[str]:
    return list(draft.pages.order_by("number").values_list("sha256", flat=True))
