"""The photo import's services (sync; the routes call them through `sync_to_async`).

A draft belongs to its uploader alone: every lookup is by organization **and** uploader (anyone else gets 404), and
the uploader's rights for the draft's mode are read again at every request. The organization's switch gates new work
(uploads, retries); drafts already made can still be read, corrected, approved, rejected and deleted.
"""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta

from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from fastapi import HTTPException

from api.vision import client
from apps.destruction.models import DestructionRecord
from apps.destruction.records import record_destruction
from apps.photo_import import log, retention
from apps.photo_import.conf import settings
from apps.photo_import.models import DraftStatus, Mode, PhotoImportAccessLog, PhotoImportDraft, PhotoImportPage
from apps.vision.errors import VisionError
from config import settings as app_settings

from . import fields as catalog
from . import limits, reading, review, serialize
from .access import Caller, require_log, require_toggle
from .pages import PreparedPage

OFF = "error.photo_import.off"
NOT_FOUND = "error.photo_import.draft_not_found"
NOT_READY = "error.photo_import.draft_not_ready"
DRAFT_APPROVED = "error.photo_import.draft_approved"
DRAFT_READING = "error.photo_import.draft_reading"
BAD_MODE = "error.photo_import.bad_mode"
BAD_GROUPS = "error.photo_import.bad_groups"
NO_FILES = "error.photo_import.no_files"
ROUND_REQUIRED = "error.photo_import.round_required"
ORPHAN_REQUIRED = "error.photo_import.orphan_required"
DOC_TYPE_REQUIRED = "error.photo_import.doc_type_required"
INVALID_GROUPS = "error.photo_import.invalid_groups"
UNKNOWN_FIELD = "error.photo_import.unknown_field"
VALUE_TOO_LONG = "error.photo_import.value_too_long"
RETRY_LIMIT = "error.photo_import.retry_limit"
DRAFT_TOO_LARGE = "error.photo_import.draft_too_large"
Trigger = DestructionRecord.Trigger
logger = logging.getLogger(__name__)


def _refuse(code: str, status: int = 400):
    raise HTTPException(status_code=status, detail=code)


# ── switch, status ──


def enabled_sync(charity) -> bool:
    return limits.settings_row_sync(charity).enabled


def ensure_on_sync(charity) -> None:
    if not enabled_sync(charity):
        _refuse(OFF, 403)


def ensure_ai_ready(charity) -> None:
    """The AI is set up and the monthly caps have room; the job checks again for each read."""
    try:
        client.ensure_ready(charity.id)
    except VisionError as refused:
        _refuse(refused.code, refused.status)


def status_sync(charity, caller: Caller) -> dict:
    problem = client.problem(charity.id)
    return {
        "enabled": enabled_sync(charity),
        "can_toggle": caller.may_toggle,
        "can_view_log": caller.may_view_log,
        "modes": caller.modes(),
        "ai": {"ready": problem is None, "problem": problem, "model": app_settings.ai.model},
        "limits": limits.limits_out_sync(charity),
    }


def set_enabled_sync(charity, caller: Caller, enabled: bool) -> dict:
    require_toggle(caller)
    with transaction.atomic():
        row = limits.settings_row_sync(charity, for_update=True)
        if row.enabled != enabled:
            row.enabled, row.changed_by, row.changed_at = enabled, caller.user, timezone.now()
            row.save()
            log.write(charity.id, log.Action.SWITCH_ON if enabled else log.Action.SWITCH_OFF, user_id=caller.user.id)
    return status_sync(charity, caller)


# ── upload ──


@dataclass(frozen=True)
class UploadPlan:
    mode: str
    groups: list[list[int]]
    round: object = None
    orphan: object = None
    doc_type: str = ""


def parse_groups(raw, file_count: int) -> list[list[int]]:
    """`[[0, 1], [2]]`: which files form which draft (every file exactly once); all files in one draft by default."""
    if raw in (None, ""):
        return [list(range(file_count))]
    try:
        groups = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        _refuse(BAD_GROUPS)
    if not isinstance(groups, list) or not groups:
        _refuse(BAD_GROUPS)
    seen: list[int] = []
    for group in groups:
        if not isinstance(group, list) or not group or not all(type(i) is int for i in group):
            _refuse(BAD_GROUPS)
        seen += group
    if sorted(seen) != list(range(file_count)):
        _refuse(BAD_GROUPS)
    return groups


def plan_upload_sync(charity, caller: Caller, mode: str, groups_raw, file_count: int, round_id, orphan_id, doc_type):
    """Everything an upload is checked against before its pages are made: mode and rights, the switch, the target,
    the AI and its monthly caps. Raises the HTTP error; answers the plan."""
    if mode not in Mode.values:
        _refuse(BAD_MODE)
    if file_count == 0:
        _refuse(NO_FILES)
    caller.require(mode)
    ensure_on_sync(charity)
    groups = parse_groups(groups_raw, file_count)
    plan = UploadPlan(mode=mode, groups=groups)
    if mode == Mode.FORM:
        if not round_id:
            _refuse(ROUND_REQUIRED)
        from api.assessments.services import round_or_404

        plan = UploadPlan(mode=mode, groups=groups, round=round_or_404(charity, round_id))
    elif mode == Mode.DOCUMENT:
        if not orphan_id:
            _refuse(ORPHAN_REQUIRED)
        if doc_type not in catalog.DOC_TYPES:
            _refuse(DOC_TYPE_REQUIRED)
        from api.orphans.common import get_file

        access = caller.orphan_access
        access.require_identity()
        orphan = get_file(charity, orphan_id)
        access.require_edit(orphan)
        plan = UploadPlan(mode=mode, groups=groups, orphan=orphan, doc_type=doc_type)
    ensure_ai_ready(charity)
    return plan


def draft_pages(plan: UploadPlan, pages_per_file: list[list[PreparedPage]]) -> list[list[PreparedPage]]:
    """The pages of each draft the upload makes. A list draft is `list_pages_per_draft` pages (one read must fit one
    answer); `groups` then only orders the files. Form and document drafts are the groups as sent."""
    drafts = [[page for index in group for page in pages_per_file[index]] for group in plan.groups]
    if plan.mode != Mode.LIST:
        return drafts
    size = max(1, settings.list_pages_per_draft)
    return [pages[start : start + size] for pages in drafts for start in range(0, len(pages), size)]


def save_upload_sync(charity, caller: Caller, plan: UploadPlan, pages_per_file: list[list[PreparedPage]]) -> dict:
    """One queued draft per group (a list: per page); its pages in private storage. The day's page limit is checked
    here, under the organization's settings row lock, so two uploads at once cannot both pass."""
    upload_id = uuid.uuid4()
    total = sum(len(pages) for pages in pages_per_file)
    per_draft = draft_pages(plan, pages_per_file)
    if any(sum(len(page.data) for page in pages) > settings.max_send_mb * 1024 * 1024 for pages in per_draft):
        _refuse(DRAFT_TOO_LARGE, 413)
    stored: list[tuple] = []
    try:
        made = _save_drafts(charity, caller, plan, upload_id, total, per_draft, stored)
    except BaseException:
        # The rows rolled back; the bytes already written would stay in storage with no row to find them by.
        for storage, name in stored:
            try:
                storage.delete(name)
            except Exception:
                logger.exception("photo import: could not delete an orphaned page object")
        raise
    drafts = PhotoImportDraft.objects.filter(pk__in=made).select_related("round", "orphan").prefetch_related("pages")
    return {"upload_id": str(upload_id), "drafts": [serialize.summary_out(d) for d in drafts.order_by("created_at")]}


def _save_drafts(charity, caller: Caller, plan: UploadPlan, upload_id, total: int, per_draft, stored) -> list:
    with transaction.atomic():
        limits.settings_row_sync(charity, for_update=True)
        limits.ensure_pages_allowed_sync(charity, total)
        made = []
        for pages in per_draft:
            draft = PhotoImportDraft.objects.create(
                charity=charity,
                created_by=caller.user,
                upload_id=upload_id,
                mode=plan.mode,
                round=plan.round,
                orphan=plan.orphan,
                doc_type=plan.doc_type,
            )
            for number, prepared in enumerate(pages, start=1):
                _store_page(draft, number, prepared, stored)
            made.append(draft.pk)
    return made


def _store_page(draft, number: int, prepared: PreparedPage, stored: list) -> PhotoImportPage:
    """`stored` collects (storage, name) of every object written, for the cleanup of a failed upload."""
    page = PhotoImportPage(
        draft=draft,
        number=number,
        width=prepared.width,
        height=prepared.height,
        size=len(prepared.data),
        sha256=prepared.sha256,
    )
    page.file.save("page.jpg", ContentFile(prepared.data), save=False)
    stored.append((page.file.storage, page.file.name))
    page.preview.save("preview.webp", ContentFile(prepared.preview), save=False)
    stored.append((page.preview.storage, page.preview.name))
    page.save()
    return page


# ── reading one's drafts ──


def _own(charity, caller: Caller, draft_id, *, for_update: bool = False) -> PhotoImportDraft:
    qs = PhotoImportDraft.objects.filter(charity=charity, created_by=caller.user, id=draft_id)
    if for_update:
        draft = qs.select_for_update().first()
    else:
        draft = qs.select_related("round", "orphan").prefetch_related("pages").first()
    if draft is None:
        _refuse(NOT_FOUND, 404)
    return draft


def shown_guards(draft, sight) -> list[str]:
    """The guarded groups (`identity`, `sensitive`, a special group) of which this draft holds a value the person
    sees: names only, never a value. They decide the step-up of a list and are what the access log's opening row
    names."""
    guards: set[str] = set()
    for group in draft.groups or []:
        for field in group["fields"]:
            definition = catalog.definition(group["kind"], field["key"])
            if field.get("value") and definition is not None and definition.guard and sight.sees(definition):
                guards.add(definition.guard)
    return sorted(guards)


def _require_mode(caller: Caller, draft) -> None:
    """The mode's rights, and identity values only after this sign-in's step-up (as in the file's identity panel):
    always for a document draft, for a list draft when it holds an identity value the person would see. Covers reading,
    correcting, approving, rejecting and retrying."""
    caller.require(draft.mode)
    if draft.mode == Mode.DOCUMENT:
        caller.orphan_access.require_identity()
    elif draft.mode == Mode.LIST and "identity" in shown_guards(draft, caller.sight(Mode.LIST)):
        caller.orphan_access.require_identity()


def list_sync(charity, caller: Caller, status: str | None = None, mode: str | None = None) -> list[dict]:
    qs = PhotoImportDraft.objects.filter(charity=charity, created_by=caller.user)
    if status:
        qs = qs.filter(status=status)
    if mode:
        qs = qs.filter(mode=mode)
    qs = qs.select_related("round", "orphan").prefetch_related("pages")[:200]
    return [serialize.summary_out(draft, caller) for draft in qs]


def _validation(charity, caller: Caller, draft) -> dict | None:
    if draft.status != DraftStatus.READY:
        return None
    return review.validate(charity, caller, draft)


# One "opened" row per person, draft and what it showed in this window: the screen asks again when a page link
# expires, and the log must stay readable.
OPENED_EVERY = timedelta(minutes=15)
# An approved draft's opening row names its source scans: the paper may show any value of the batch.
OPENED_SOURCES = "sources"


def _log_opening(charity, caller: Caller, draft) -> None:
    """Every opening that shows something: values (a ready draft) or page images (a failed draft's photos, an
    approved draft's source scans). Not while queued or read (the screen polls and shows neither), and once per
    person, draft and code in `OPENED_EVERY`. `draft.pages` is prefetched by `_own`."""
    if draft.status in (DraftStatus.QUEUED, DraftStatus.READING):
        return
    shows_scans = serialize.shows_pages(draft, caller) and bool(list(draft.pages.all()))
    if not draft.groups and not shows_scans:
        return
    if draft.status == DraftStatus.APPROVED:
        code = OPENED_SOURCES
    else:
        code = ",".join(shown_guards(draft, caller.sight(draft.mode)))
    recent = PhotoImportAccessLog.objects.filter(
        charity=charity, draft_ref=draft.pk, user=caller.user, action=log.Action.OPENED, code=code,
        at__gte=timezone.now() - OPENED_EVERY,
    )  # fmt: skip
    if recent.exists():
        return
    log.write(charity.id, log.Action.OPENED, user_id=caller.user.id, draft=draft, code=code)


def detail_sync(charity, caller: Caller, draft_id, *, opened: bool = True) -> dict:
    draft = _own(charity, caller, draft_id)
    _require_mode(caller, draft)
    if opened:
        _log_opening(charity, caller, draft)
    return serialize.detail_out(draft, caller, _validation(charity, caller, draft))


# ── corrections ──


def _ready_for_update(charity, caller: Caller, draft_id) -> PhotoImportDraft:
    draft = _own(charity, caller, draft_id, for_update=True)
    _require_mode(caller, draft)
    if draft.status != DraftStatus.READY:
        _refuse(NOT_READY, 409)
    return draft


def _merged_fields(kind: str, sent: list[dict], old: dict | None, sight, doc_type: str) -> list[dict]:
    allowed = {f.key for f in catalog.fields_for(kind, sight, doc_type)}
    previous = {f["key"]: f for f in (old or {}).get("fields", [])}
    out, seen = [], set()
    for item in sent:
        key = item.get("key")
        value = reading.clean_value(item.get("value", ""))
        # A field that could not be read holds nothing: whoever may not see it may still leave it empty, so that the
        # draft can be approved.
        leaves_empty = key in previous and review.unread(previous[key]) and not value and bool(item.get("confirmed"))
        if key not in allowed and not leaves_empty:
            _refuse(UNKNOWN_FIELD, 422)
        if key in seen:
            _refuse(INVALID_GROUPS, 422)
        seen.add(key)
        if len(value) > reading.MAX_VALUE_LENGTH:
            _refuse(VALUE_TOO_LONG, 422)
        before = previous.get(key)
        edited = before is None or before["value"] != value
        out.append({
            "key": key,
            "value": value,
            "page": before["page"] if before else None,
            "box": before["box"] if before else None,
            "unsure": bool(before["unsure"]) if before else False,
            "confirmed": edited or bool(item.get("confirmed")),
            "edited": edited or bool(before and before.get("edited")),
        })  # fmt: skip
    # A value the person cannot see stays as it was: they could not have sent it.
    out += [field for key, field in previous.items() if key not in allowed and key not in seen]
    return out


def _check_shape(mode: str, groups: list[dict]) -> None:
    kinds = [g["kind"] for g in groups]
    if mode in catalog.SINGLE_KIND:
        single = catalog.SINGLE_KIND[mode]
        if kinds.count(single) != 1 or kinds[0] != single:
            _refuse(INVALID_GROUPS, 422)
    rows = kinds.count(catalog.ROW_KIND.get(mode, ""))
    limit = settings.max_members if mode == Mode.FORM else settings.max_rows
    if rows > limit or any(kind not in catalog.MODE_KINDS[mode] for kind in kinds):
        _refuse(INVALID_GROUPS, 422)


def merge_groups(draft, sent: list[dict], sight) -> list[dict]:
    stored = {g["id"]: g for g in draft.groups or []}
    merged, used = [], set()
    for item in sent:
        kind = item.get("kind")
        if kind not in catalog.MODE_KINDS[draft.mode]:
            _refuse(INVALID_GROUPS, 422)
        old = stored.get(item.get("id") or "")
        if old is not None and (old["kind"] != kind or old["id"] in used):
            _refuse(INVALID_GROUPS, 422)
        group_id = old["id"] if old is not None else reading.group_id()
        used.add(group_id)
        merged.append({
            "id": group_id,
            "kind": kind,
            "fields": _merged_fields(kind, item.get("fields") or [], old, sight, draft.doc_type),
        })  # fmt: skip
    _check_shape(draft.mode, merged)
    return merged


def patch_sync(charity, caller: Caller, draft_id, groups: list[dict]) -> dict:
    with transaction.atomic():
        draft = _ready_for_update(charity, caller, draft_id)
        draft.groups = merge_groups(draft, groups, caller.sight(draft.mode))
        draft.save(update_fields=["groups", "updated_at"])
    return detail_sync(charity, caller, draft_id, opened=False)


# ── decisions ──


def approve_sync(charity, caller: Caller, draft_id, on_duplicate: str = "skip") -> dict:
    with transaction.atomic():
        draft = _ready_for_update(charity, caller, draft_id)
        review.ensure_approvable(draft)
        validation = review.validate(charity, caller, draft)
        if review.has_errors(validation):
            _refuse(review.FIX_ERRORS_FIRST, 422)
        if draft.mode == Mode.LIST:
            result = review.write_list(charity, caller, draft, on_duplicate)
        elif draft.mode == Mode.FORM:
            result = review.write_form(charity, caller, draft)
        else:
            result = review.write_document(charity, caller, draft)
        _mark_approved(draft, caller, result)
    draft = _own(charity, caller, draft_id)
    return {"draft": serialize.detail_out(draft, caller, None), "result": result}


def _mark_approved(draft, caller: Caller, result: dict) -> None:
    had_values = bool(draft.groups)
    draft.status, draft.decided_at = DraftStatus.APPROVED, timezone.now()
    draft.groups, draft.notes = [], []
    draft.result = review.stored_result(result)
    if result["kind"] == "orphan_import" and result.get("import_id") and result.get("created"):
        draft.orphan_import_id = result["import_id"]
    if result["kind"] == "assessment_import" and result.get("import_id"):
        draft.assessment_import_id = result["import_id"]
    draft.save()
    log.write(draft.charity_id, log.Action.APPROVED, user_id=caller.user.id, draft=draft)
    if had_values:
        record_destruction(
            draft.charity_id, Trigger.USER_DELETE, {"photo_import_values": 1}, method="delete", run_by=retention.RUN_BY
        )
    # A document's pages became the file's document; a batch that made nothing has nothing to be the source of.
    if not (draft.orphan_import_id or draft.assessment_import_id):
        retention.drop_pages([draft.pk], charity_id=draft.charity_id, trigger=Trigger.USER_DELETE)


def reject_sync(charity, caller: Caller, draft_id) -> dict:
    with transaction.atomic():
        draft = _own(charity, caller, draft_id, for_update=True)
        _require_mode(caller, draft)
        if draft.status not in (DraftStatus.READY, DraftStatus.FAILED):
            _refuse(NOT_READY, 409)
        had_values = bool(draft.groups)
        draft.status, draft.decided_at = DraftStatus.REJECTED, timezone.now()
        draft.groups, draft.notes = [], []
        draft.save()
        log.write(charity.id, log.Action.REJECTED, user_id=caller.user.id, draft=draft)
        if had_values:
            record_destruction(
                charity.id, Trigger.USER_DELETE, {"photo_import_values": 1}, method="delete", run_by=retention.RUN_BY
            )
        retention.drop_pages([draft.pk], charity_id=charity.id, trigger=Trigger.USER_DELETE)
    return detail_sync(charity, caller, draft_id, opened=False)


def delete_sync(charity, caller: Caller, draft_id) -> None:
    with transaction.atomic():
        draft = _own(charity, caller, draft_id, for_update=True)
        if draft.status == DraftStatus.APPROVED:
            _refuse(DRAFT_APPROVED, 409)
        if draft.status == DraftStatus.READING:  # its pages are with the model now: the send row needs them
            _refuse(DRAFT_READING, 409)
        pages = PhotoImportPage.objects.filter(draft=draft)
        counts = {"photo_import_drafts": 1, **retention.page_counts(pages)}
        if draft.groups:
            counts["photo_import_values"] = 1
        log.write(charity.id, log.Action.DELETED, user_id=caller.user.id, draft=draft)
        for page in pages:
            page.delete()
        draft.delete()
        record_destruction(charity.id, Trigger.USER_DELETE, counts, method="delete", run_by=retention.RUN_BY)


def retry_sync(charity, caller: Caller, draft_id) -> dict:
    with transaction.atomic():
        draft = _own(charity, caller, draft_id, for_update=True)
        _require_mode(caller, draft)
        if draft.status != DraftStatus.FAILED:
            _refuse(NOT_READY, 409)
        sends = PhotoImportAccessLog.objects.filter(charity=charity, draft_ref=draft.pk, action=log.Action.SEND)
        if sends.count() >= settings.max_sends_per_draft:
            _refuse(RETRY_LIMIT, 409)
        ensure_on_sync(charity)
        ensure_ai_ready(charity)
        pages = PhotoImportPage.objects.filter(draft=draft).count()
        if not pages:
            _refuse(NOT_READY, 409)
        limits.settings_row_sync(charity, for_update=True)
        limits.ensure_pages_allowed_sync(charity, pages)  # they are sent, and paid, once more
        draft.status, draft.error_code = DraftStatus.QUEUED, ""
        draft.save(update_fields=["status", "error_code", "updated_at"])
    return detail_sync(charity, caller, draft_id, opened=False)


# ── the access log ──


def access_log_sync(charity, caller: Caller, limit: int = 100, before_id: int | None = None) -> list[dict]:
    """Newest first; `before_id` pages back (rows older than that row)."""
    require_log(caller)
    rows = PhotoImportAccessLog.objects.filter(charity=charity)
    if before_id is not None:
        rows = rows.filter(id__lt=before_id)
    rows = rows.select_related("user").order_by("-id")[: max(1, min(limit, 500))]
    return [serialize.log_out(row) for row in rows]
