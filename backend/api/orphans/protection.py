"""The sealed protection track: `orphans.protection` only.

Everyone else gets the same 403 from the route's permission check (`error.auth.permission_denied`) whether a record
exists or not, and nothing of it appears anywhere else (file tabs, lists, exports, notification texts, the file's
change book, the generic history, search). Every list, open and change is written to
`ProtectionAccessLog`, which only `orphans.protection` reads.

Closing needs "reported to the child-protection ministry: yes / no" and the reason either way.
"""

from django.db import transaction
from django.utils import timezone
from fastapi import HTTPException

from apps.beneficiaries.models import BeneficiaryHousehold
from apps.orphans import choices as c
from apps.orphans.models import OrphanFile, ProtectionAccessLog, ProtectionConcern, ProtectionFollowUp

from .access import OrphanAccess
from .common import charity_today

LIST_MAX = 200
LOG_MAX = 500
TEXTS = ("observed", "actions_taken")
A = ProtectionAccessLog.Action


def _refuse(code: str, status: int = 400):
    raise HTTPException(status_code=status, detail=code)


def _gone():
    return HTTPException(status_code=404, detail="error.orphans.concern_not_found")


def _log(charity, user, action: str, concern=None, detail: str = "") -> None:
    ProtectionAccessLog.objects.create(
        charity=charity,
        concern=concern,
        concern_ref=concern.pk if concern is not None else None,
        user=user,
        user_ref=user.pk,
        action=action,
        detail=detail[:100],
    )


def _person(user) -> dict | None:
    return {"id": user.id, "name": user.full_name} if user is not None else None


def _orphan_out(concern: ProtectionConcern, access: OrphanAccess) -> dict | None:
    """The file the record names; after the file's delete (or an import rollback) only the number it was opened on
    (`id` null)."""
    orphan = concern.orphan
    if orphan is None:
        return {"id": None, "file_number": concern.orphan_file_number} if concern.orphan_file_number else None
    out = {"id": orphan.id, "file_number": orphan.file_number}
    if access.full_view:
        out["full_name"] = orphan.child.full_name
    return out


def _household_out(concern: ProtectionConcern) -> dict:
    """The household; after its delete only the code it had (`id` null): the record is detached, never lost."""
    if concern.household_id is None:
        return {"id": None, "code": concern.household_code}
    return {"id": concern.household_id, "code": concern.household.code}


def concern_out(concern: ProtectionConcern, access: OrphanAccess, *, follow_ups: bool = False) -> dict:
    data = {
        "id": concern.id,
        "household": _household_out(concern),
        "orphan": _orphan_out(concern, access),
        "source": concern.source,
        "source_assessment_id": concern.source_assessment_id,
        "concern_type": concern.concern_type,
        "risk_level": concern.risk_level,
        "status": concern.status,
        "observed": concern.observed,
        "actions_taken": concern.actions_taken,
        "reported_to_ministry": concern.reported_to_ministry,
        "ministry_report_reason": concern.ministry_report_reason,
        "reported_on": concern.reported_on,
        "next_follow_up_on": concern.next_follow_up_on,
        "closing_note": concern.closing_note,
        "opened_by": _person(concern.opened_by),
        "opened_at": concern.opened_at,
        "closed_by": _person(concern.closed_by),
        "closed_at": concern.closed_at,
        "created_at": concern.created_at,
        "updated_at": concern.updated_at,
    }
    if follow_ups:
        data["follow_ups"] = [
            {
                "id": row.id,
                "happened_on": row.happened_on,
                "note": row.note,
                "next_follow_up_on": row.next_follow_up_on,
                "created_by": _person(row.created_by),
                "created_at": row.created_at,
            }
            for row in concern.follow_ups.select_related("created_by")
        ]
    return data


def _concerns(charity):
    return ProtectionConcern.objects.filter(charity=charity).select_related(
        "household", "orphan__child", "opened_by", "closed_by"
    )


def _get(charity, concern_id, *, for_update: bool = False) -> ProtectionConcern:
    rows = ProtectionConcern.objects.filter(charity=charity) if for_update else _concerns(charity)
    if for_update:
        rows = rows.select_for_update()
    found = rows.filter(pk=concern_id).first()
    if found is None:
        raise _gone()
    return found


def list_sync(charity, user, access: OrphanAccess, status: str | None) -> list[dict]:
    access.require("protection")
    rows = _concerns(charity)
    if status:
        rows = rows.filter(status=status)
    out = [concern_out(row, access) for row in rows[:LIST_MAX]]
    _log(charity, user, A.LIST, detail=f"{len(out)}")
    return out


def detail_sync(charity, user, access: OrphanAccess, concern_id) -> dict:
    access.require("protection")
    concern = _get(charity, concern_id)
    _log(charity, user, A.VIEW, concern)
    return concern_out(concern, access, follow_ups=True)


def _orphan_of(charity, household_id, orphan_id):
    if not orphan_id:
        return None
    found = OrphanFile.objects.filter(charity=charity, household_id=household_id, pk=orphan_id).first()
    if found is None:
        _refuse("error.orphans.file_not_found", 404)
    return found


def _texts(data: dict) -> dict:
    return {name: (data[name] or "").strip() for name in TEXTS if name in data}


def create_sync(charity, user, access: OrphanAccess, data: dict) -> dict:
    access.require("protection")
    with transaction.atomic():
        household = BeneficiaryHousehold.objects.filter(charity=charity, pk=data["household_id"]).first()
        if household is None:
            _refuse("error.orphans.household_not_found", 404)
        orphan = _orphan_of(charity, household.pk, data.get("orphan_id"))
        concern = ProtectionConcern.objects.create(
            charity=charity,
            household=household,
            orphan=orphan,
            household_code=household.code,
            orphan_file_number=orphan.file_number if orphan is not None else "",
            source=c.ConcernSource.MANUAL,
            concern_type=data["concern_type"],
            risk_level=data["risk_level"],
            status=c.ConcernStatus.OPEN,
            next_follow_up_on=data.get("next_follow_up_on"),
            opened_by=user,
            opened_at=timezone.now(),
            created_by=user,
            **_texts(data),
        )
        _log(charity, user, A.CREATE, concern)
    return concern_out(_get(charity, concern.pk), access, follow_ups=True)


def update_sync(charity, user, access: OrphanAccess, concern_id, data: dict) -> dict:
    """Edit an unfinished record; `open: true` turns a draft (opened by an assessment flag or a wellbeing 1) into an
    open record once the officer has looked at it."""
    access.require("protection")
    with transaction.atomic():
        concern = _get(charity, concern_id, for_update=True)
        if concern.status == c.ConcernStatus.CLOSED:
            _refuse("error.orphans.concern_closed", 409)
        for name in ("concern_type", "risk_level"):
            if data.get(name):
                setattr(concern, name, data[name])
        if "next_follow_up_on" in data:
            concern.next_follow_up_on = data["next_follow_up_on"]
        if "orphan_id" in data:
            concern.orphan = _orphan_of(charity, concern.household_id, data["orphan_id"])
            concern.orphan_file_number = concern.orphan.file_number if concern.orphan is not None else ""
        for name, value in _texts(data).items():
            setattr(concern, name, value)
        if data.get("open") and concern.status == c.ConcernStatus.DRAFT:
            if not (concern.concern_type and concern.risk_level):
                _refuse("error.orphans.concern_incomplete")
            concern.status, concern.opened_by, concern.opened_at = c.ConcernStatus.OPEN, user, timezone.now()
        concern.save()
        _log(charity, user, A.UPDATE, concern)
    return concern_out(_get(charity, concern.pk), access, follow_ups=True)


def follow_up_sync(charity, user, access: OrphanAccess, concern_id, data: dict) -> dict:
    access.require("protection")
    if data["happened_on"] > charity_today(charity):
        _refuse("error.orphans.date_in_future")
    with transaction.atomic():
        concern = _get(charity, concern_id, for_update=True)
        if concern.status == c.ConcernStatus.CLOSED:
            _refuse("error.orphans.concern_closed", 409)
        ProtectionFollowUp.objects.create(
            concern=concern,
            happened_on=data["happened_on"],
            note=(data.get("note") or "").strip(),
            next_follow_up_on=data.get("next_follow_up_on"),
            created_by=user,
        )
        concern.next_follow_up_on = data.get("next_follow_up_on")
        concern.save(update_fields=["next_follow_up_on", "updated_at"])
        _log(charity, user, A.FOLLOW_UP, concern)
    return concern_out(_get(charity, concern.pk), access, follow_ups=True)


def close_sync(charity, user, access: OrphanAccess, concern_id, data: dict) -> dict:
    """Closing records whether it was reported to the ministry, and why (either way) — child-protection practice."""
    access.require("protection")
    reason = (data.get("ministry_report_reason") or "").strip()
    if data.get("reported_to_ministry") is None:
        _refuse("error.orphans.ministry_report_required")
    if len(reason) < 3:
        _refuse("error.orphans.ministry_reason_required")
    if data["reported_to_ministry"] and not data.get("reported_on"):
        _refuse("error.orphans.reported_on_required")
    with transaction.atomic():
        concern = _get(charity, concern_id, for_update=True)
        if concern.status == c.ConcernStatus.CLOSED:
            _refuse("error.orphans.concern_closed", 409)
        concern.reported_to_ministry = data["reported_to_ministry"]
        concern.ministry_report_reason = reason[:1000]
        concern.reported_on = data.get("reported_on") if data["reported_to_ministry"] else None
        concern.closing_note = (data.get("closing_note") or "").strip()[:1000]
        concern.status, concern.closed_by, concern.closed_at = c.ConcernStatus.CLOSED, user, timezone.now()
        concern.next_follow_up_on = None
        concern.save()
        _log(charity, user, A.CLOSE, concern)
    return concern_out(_get(charity, concern.pk), access, follow_ups=True)


def reopen_sync(charity, user, access: OrphanAccess, concern_id) -> dict:
    access.require("protection")
    with transaction.atomic():
        concern = _get(charity, concern_id, for_update=True)
        if concern.status != c.ConcernStatus.CLOSED:
            _refuse("error.orphans.concern_not_closed", 409)
        concern.status, concern.closed_by, concern.closed_at = c.ConcernStatus.OPEN, None, None
        concern.save()
        _log(charity, user, A.REOPEN, concern)
    return concern_out(_get(charity, concern.pk), access, follow_ups=True)


def access_log_sync(charity, access: OrphanAccess, concern_id=None, limit: int = 100) -> list[dict]:
    access.require("protection")
    rows = ProtectionAccessLog.objects.filter(charity=charity).select_related("user")
    if concern_id:
        rows = rows.filter(concern_ref=concern_id)
    return [
        {
            "id": row.id,
            "concern_id": row.concern_ref,
            "user": _person(row.user) if row.user_id else {"id": row.user_ref, "name": ""},
            "action": row.action,
            "detail": row.detail,
            "at": row.at,
        }
        for row in rows[: max(1, min(limit, LOG_MAX))]
    ]
