"""Reading queued drafts outside any request (`photo_import_tick`, every minute) and the daily retention pass.

One draft at a time, oldest first, at most `drafts_per_tick` a minute and within `tick_budget_seconds`. Before a read
the draft is claimed with its organization's settings row locked: the switch, the uploader's active staff membership
and rights for the mode (the document's file still editable by them) and the orphan module are checked again. The AI
layer then reserves the read's cost against the monthly caps and calls the model, with no lock held. The answer is
stored only if the draft is still being read. A usage record exists exactly when the pages were sent, and each send
writes a content-free `send` row (the pages' SHA-256, model, cost, outcome).
"""

import logging
import time
import uuid
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from fastapi import HTTPException

from api.modules.gate import ensure_module_sync
from api.vision.client import Page
from apps.photo_import import log, retention
from apps.photo_import.conf import settings
from apps.photo_import.models import DraftStatus, PhotoImportDraft
from apps.vision import ledger
from apps.vision.errors import Unreadable, VisionError

from . import limits, reading
from .access import Caller, staff_permissions

logger = logging.getLogger(__name__)

READ_FAILED = "error.photo_import.read_failed"
ACCESS_LOST = "error.photo_import.access_lost"
INTERRUPTED = "error.photo_import.interrupted"
OFF = "error.photo_import.off"


class Refused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _owner_caller(draft) -> Caller:
    if draft.created_by is None:
        raise Refused(ACCESS_LOST)
    try:
        ensure_module_sync(draft.charity_id, "orphans")
    except HTTPException as refused:
        raise Refused(str(refused.detail)) from None
    permissions = staff_permissions(draft.created_by, draft.charity)
    caller = Caller(draft.created_by, draft.charity, permissions or frozenset())
    if permissions is None or not caller.may(draft.mode):
        raise Refused(ACCESS_LOST)
    if draft.mode == "document" and (draft.orphan is None or not caller.orphan_access.may_edit(draft.orphan)):
        raise Refused(ACCESS_LOST)
    return caller


def claim(draft_id) -> tuple[PhotoImportDraft, Caller] | str:
    """Lock the draft and its organization's row and check everything again. Answers the claim, or "skipped" (no
    longer queued) / "failed" (refused now, with its code on the draft)."""
    with transaction.atomic():
        draft = PhotoImportDraft.objects.select_for_update().filter(pk=draft_id, status=DraftStatus.QUEUED).first()
        if draft is None:
            return "skipped"
        row = limits.settings_row_sync(draft.charity, for_update=True)
        try:
            if not row.enabled:
                raise Refused(OFF)
            caller = _owner_caller(draft)
        except Refused as refused:
            draft.status, draft.error_code = DraftStatus.FAILED, refused.code[:80]
            draft.save(update_fields=["status", "error_code", "updated_at"])
            return "failed"
        draft.status, draft.attempt_id, draft.reading_started_at = DraftStatus.READING, uuid.uuid4(), timezone.now()
        draft.save(update_fields=["status", "attempt_id", "reading_started_at", "updated_at"])
    return draft, caller


def _pages(draft) -> list[Page]:
    out = []
    for page in draft.pages.order_by("number"):
        with page.file.open("rb") as handle:
            out.append(Page(handle.read(), page.width, page.height))
    return out


def _finish(draft, *, hashes: list[str], built=None, code: str = "") -> None:
    """`hashes`: the pages' SHA-256 as they were sent, taken before the call (the rows may be gone by now)."""
    usage = ledger.find(draft.attempt_id)
    with transaction.atomic():
        current = PhotoImportDraft.objects.select_for_update().filter(pk=draft.pk).first()
        if current is not None and current.status == DraftStatus.READING and current.attempt_id == draft.attempt_id:
            if usage is not None:
                current.cost_usd, current.model = current.cost_usd + usage.cost_usd, usage.model
            if built is not None:
                current.status, current.error_code = DraftStatus.READY, ""
                current.groups, current.notes, current.matches_type = built.groups, built.notes, built.matches_type
                current.read_at = timezone.now()
            else:
                current.status, current.error_code = DraftStatus.FAILED, code[:80]
            current.save()
        if usage is not None:
            log.write(
                draft.charity_id, log.Action.SEND, user_id=draft.created_by_id, draft=draft, page_hashes=hashes,
                model=usage.model, cost_usd=usage.cost_usd, outcome="ok" if built is not None else "failed", code=code,
            )  # fmt: skip


def read_one(draft_id) -> str:
    """Claim and read one draft; answers its outcome ("ready", "failed", "skipped")."""
    claimed = claim(draft_id)
    if isinstance(claimed, str):
        return claimed
    draft, caller = claimed
    sight = caller.sight(draft.mode)
    hashes = log.page_hashes(draft)
    try:
        pages = _pages(draft)
        answer = reading.read(draft.charity_id, draft.attempt_id, draft.mode, sight, draft.doc_type, pages)
        built = reading.build(draft.mode, answer, sight, draft.doc_type, [(p.width, p.height) for p in pages])
        reading.mark_existing_households(draft.charity_id, draft.mode, built.groups)
    except VisionError as refused:
        # An answer that was cut short, declined or of the wrong shape: this page could not be read.
        _finish(draft, hashes=hashes, code=READ_FAILED if isinstance(refused, Unreadable) else refused.code)
        return "failed"
    except Exception as failed:
        # No traceback: an error reporter would keep its frames, and they hold the pages and the values read.
        logger.error("photo import read of draft %s failed: %s", draft.pk, type(failed).__name__)
        _finish(draft, hashes=hashes, code=READ_FAILED)
        return "failed"
    _finish(draft, hashes=hashes, built=built)
    return "ready"


def fail_stale_reads(now=None) -> int:
    """A read left "reading" by a killed worker fails (and may be retried). If its pages were sent, the `send` row is
    written now (failed, interrupted), and the cost reserved for it stays counted."""
    cutoff = (now or timezone.now()) - timedelta(minutes=settings.stale_read_minutes)
    stale = PhotoImportDraft.objects.filter(status=DraftStatus.READING, reading_started_at__lt=cutoff)
    failed = 0
    for draft_id in list(stale.values_list("id", flat=True)):
        with transaction.atomic():
            draft = stale.select_for_update().filter(pk=draft_id).first()
            if draft is None:
                continue
            ledger.interrupt(draft.attempt_id)
            _finish(draft, hashes=log.page_hashes(draft), code=INTERRUPTED)
        failed += 1
    return failed


def _clock() -> float:
    return time.monotonic()


def run_reads(limit: int | None = None) -> dict:
    """At most `drafts_per_tick` drafts, and none claimed once `tick_budget_seconds` have passed: the rest wait for
    the next minute (the scheduler's other jobs run in between)."""
    started = _clock()
    counts = {"interrupted": fail_stale_reads(), "ready": 0, "failed": 0, "skipped": 0, "waiting": 0}
    queued = PhotoImportDraft.objects.filter(status=DraftStatus.QUEUED).order_by("created_at")
    for draft_id in list(queued.values_list("id", flat=True)[: limit or settings.drafts_per_tick]):
        if _clock() - started >= settings.tick_budget_seconds:
            counts["waiting"] += 1
            continue
        counts[read_one(draft_id)] += 1
    return {key: value for key, value in counts.items() if value}


def run_retention() -> dict:
    purged = retention.purge()
    return {"purged": sum(purged.values()), "source_scans_dropped": retention.sweep_sources()}
