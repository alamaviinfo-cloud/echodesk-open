"""Orphan files: list, detail, create, edit, status, delete, the protected reads (sync services).

Every write keeps the file's own books: `OrphanChange` (programme-level values; identity and health only as "changed"),
`OrphanCareChange` when the care arrangement changes, `OrphanStatusLog` for the programme status.
"""

import operator
from datetime import date, timedelta
from functools import reduce
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q, RestrictedError
from django.utils import timezone
from fastapi import HTTPException

from api.beneficiaries.services import birth_years
from api.scoping import INVALID_REFERENCE, ensure_member_users_sync
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans import checklist, classify, codes, duplicates, stepup
from apps.orphans import choices as c
from apps.orphans import custom_fields as cf
from apps.orphans.models import (
    OrphanAccessLog,
    OrphanCareChange,
    OrphanChange,
    OrphanFile,
    OrphanHealth,
    OrphanIdentity,
    OrphanStatusLog,
)

from . import serialize
from .access import OrphanAccess
from .common import charity_today, domain, file_qs, get_file
from .serialize import CARE_FIELDS, View

PAGE_MAX = 200
CHILD_FIELDS = ("first_name", "last_name", "gender", "date_of_birth")
# Programme-level fields edited through PATCH (the status has its own route).
EDITABLE = tuple(name for name in serialize.FILE_FIELDS if name not in serialize.PROGRAM_FIELDS) + (
    "intake_date",
    "next_visit_date",
    "planned_exit_date",
    "planned_exit_route",
)


def view_for(charity, access: OrphanAccess) -> View:
    return View(today=charity_today(charity), settings=codes.settings_for(charity), access=access)


def know_ages(view: View, children) -> None:
    """Gives the view the birth years of the children without a date of birth (one query, or none)."""
    view.birth_years = birth_years([child for child in children if child.date_of_birth is None])


def _refuse(code: str, status: int = 400):
    raise HTTPException(status_code=status, detail=code)


# ── reading ──


def _problems(orphan: OrphanFile, today: date) -> dict:
    documents = list(orphan.documents.all())
    consents = list(orphan.consents.all())
    images = any(m.kind in c.FACELESS_KINDS for m in orphan.media.all())
    return {
        "documents": checklist.document_problems(orphan, documents, today),
        "consents": checklist.missing_consents(orphan, consents, today, has_images=images),
    }


def _with_books(qs):
    return qs.prefetch_related("documents", "consents", "media")


def _filtered(charity, access: OrphanAccess, filters: dict, today: date):
    qs = file_qs(charity)
    if filters.get("status"):
        qs = qs.filter(status__in=filters["status"])
    if filters.get("waiting") is not None:
        qs = qs.filter(waiting_since__isnull=not filters["waiting"])
    if filters.get("gender"):
        qs = qs.filter(child__gender=filters["gender"])
    low, high = filters.get("age_min"), filters.get("age_max")
    if low is not None or high is not None:
        born = Q(child__date_of_birth__isnull=False)
        if low is not None:
            born &= Q(child__date_of_birth__lte=classify.birthday(today, -low))
        if high is not None:
            born &= Q(child__date_of_birth__gte=classify.birthday(today, -(high + 1)) + timedelta(days=1))
        # A child without a date of birth is found by the estimated age the list shows (`View.age`).
        undated = Beneficiary.objects.filter(charity=charity, orphan_file__isnull=False, date_of_birth__isnull=True)
        ages = {pk: today.year - year for pk, year in birth_years(undated).items()}
        fits = [pk for pk, age in ages.items() if (low is None or age >= low) and (high is None or age <= high)]
        qs = qs.filter(born | Q(child_id__in=fits))
    term = (filters.get("q") or "").strip()
    if filters.get("orphan_class"):
        # A group finds every child in it, also those whose class label is another of their groups.
        wanted = [
            classify.group_q(value) if value in classify.GROUPS else Q(orphan_class=value)
            for value in filters["orphan_class"]
        ]
        qs = qs.filter(reduce(operator.or_, wanted))
    if filters.get("community"):
        qs = qs.filter(household__community__iexact=filters["community"])
    if filters.get("country"):
        qs = qs.filter(household__country__iexact=filters["country"])
    if filters.get("source_partner"):
        qs = qs.filter(source_partner__iexact=filters["source_partner"])
    if filters.get("source_period"):
        qs = qs.filter(source_period__iexact=filters["source_period"])
    qs = _custom_filtered(charity, qs, filters.get("custom") or [])
    worker = filters.get("worker")
    if worker == "me":
        qs = qs.filter(responsible_worker_id=access.user_id)
    elif worker == "none":
        qs = qs.filter(responsible_worker__isnull=True)
    elif worker:
        qs = qs.filter(responsible_worker_id=worker)
    if term:
        words = Q()
        for word in term.split()[:4]:
            words &= Q(child__first_name__icontains=word) | Q(child__last_name__icontains=word)
        qs = qs.filter(
            words | Q(file_number__icontains=term) | Q(legacy_code__icontains=term) | Q(household__code__iexact=term)
        )
    return qs


def _custom_filtered(charity, qs, wanted: list[str]):
    """The list filter "key:value" pairs for single-choice and yes/no fields (never a sensitive one: a filter
    on it would be a reverse lookup for someone without `orphans.identity`). A file field or a household field."""
    from django.db.models.fields.json import KeyTransform

    if not wanted:
        return qs
    known = cf.by_key(charity.id)
    for index, pair in enumerate(wanted[:10]):
        key, _, raw = pair.partition(":")
        definition = known.get(key)
        if (
            definition is None
            or definition.sensitive
            or definition.field_type not in (cf.T.SELECT, cf.T.YES_NO, cf.T.MULTI_SELECT)
        ):
            _refuse("error.orphans.invalid_filter")
        try:
            value = cf.clean(definition, raw)
        except cf.CustomValueError:
            _refuse("error.orphans.invalid_filter")
        source = "household__orphan_values__values" if definition.target == cf.HOUSEHOLD else "custom_values"
        name = f"_custom_{index}"
        qs = qs.alias(**{name: KeyTransform(key, source)})
        if definition.field_type == cf.T.MULTI_SELECT:
            # A list stored as JSON text: the option in quotes is in it (works on every engine).
            qs = qs.filter(**{f"{name}__icontains": f'"{value[0]}"'}) if value else qs
        else:
            qs = qs.filter(**{name: value})
    return qs


ORDERINGS = {
    "file_number": ("file_number",),
    "-created_at": ("-created_at",),
    "name": ("child__first_name", "child__last_name"),
    "waiting": ("waiting_since", "file_number"),
    "next_visit": ("next_visit_date", "file_number"),
}


def list_sync(charity, access: OrphanAccess, filters: dict) -> dict:
    view = view_for(charity, access)
    qs = _filtered(charity, access, filters, view.today)
    order = ORDERINGS.get(filters.get("ordering") or "", ("file_number",))
    qs = qs.order_by(*order)
    page = max(int(filters.get("page") or 1), 1)
    size = max(1, min(int(filters.get("page_size") or 50), PAGE_MAX))
    if filters.get("missing_documents") is not None:
        wanted = filters["missing_documents"]
        everything = list(_with_books(qs))
        kept = [(o, _problems(o, view.today)) for o in everything]
        kept = [(o, p) for o, p in kept if bool(p["documents"]) == wanted]
        total, rows = len(kept), kept[(page - 1) * size : page * size]
    else:
        total = qs.count()
        rows = [(o, _problems(o, view.today)) for o in _with_books(qs)[(page - 1) * size : page * size]]
    know_ages(view, [o.child for o, _ in rows])
    items = [serialize.row_full(o, view, problems=len(p["documents"]) + len(p["consents"])) for o, p in rows]
    return {"items": items, "total": total, "page": page, "sources": _sources(charity)}


def _sources(charity) -> dict:
    """The list sources in use, for the list's source filter."""
    files = OrphanFile.objects.filter(charity=charity)
    return {
        name: sorted(set(files.exclude(**{field: ""}).values_list(field, flat=True).distinct()))[:100]
        for name, field in (("partners", "source_partner"), ("periods", "source_period"))
    }


def _siblings(orphan: OrphanFile):
    return (
        OrphanFile.objects.filter(charity_id=orphan.charity_id, household_id=orphan.household_id)
        .exclude(id=orphan.id)
        .select_related("child")
        .order_by("child__date_of_birth")
    )


def detail_sync(charity, access: OrphanAccess, orphan_id) -> dict:
    view = view_for(charity, access)
    orphan = get_file(charity, orphan_id)
    _log_access(charity, access, orphan, OrphanAccessLog.Action.VIEW)
    others = list(_siblings(orphan))
    know_ages(view, [orphan.child, *(s.child for s in others)])
    siblings = [serialize.sibling_out(s, view) for s in others]
    data = serialize.detail_full(orphan, view, siblings=siblings, problems=_problems(orphan, view.today))
    custom = cf.values_out(orphan, sensitive=False)
    data["custom"], data["household_custom"] = custom["file"], custom["household"]
    data["custom_missing"] = cf.missing_required(orphan)
    data["household_members"] = Beneficiary.objects.filter(household_id=orphan.household_id).count()
    # The intake range (0–14) is about the age when the child was taken in, not today's age.
    age = classify.age_on(orphan.child.date_of_birth, orphan.intake_date or view.today)
    settings = view.settings
    data["age_in_intake_range"] = None if age is None else settings.intake_min_age <= age <= settings.intake_max_age
    from .workflow_api import pending_out, score_summary

    data["pending_decision"] = pending_out(orphan, access)
    data["score"] = score_summary(orphan, settings, view.today)
    return data


def _log_access(charity, access: OrphanAccess, orphan: OrphanFile, action: str, detail: str = "") -> None:
    stepup.log_file(charity, access.user_id, orphan, action, detail)


def identity_sync(charity, access: OrphanAccess, orphan_id) -> dict:
    access.require_identity()
    orphan = get_file(charity, orphan_id)
    _log_access(charity, access, orphan, OrphanAccessLog.Action.IDENTITY)
    return serialize.identity_out(orphan)


def health_sync(charity, access: OrphanAccess, orphan_id) -> dict:
    access.require_health()
    orphan = get_file(charity, orphan_id)
    _log_access(charity, access, orphan, OrphanAccessLog.Action.HEALTH)
    return serialize.health_out(orphan)


# ── duplicate guard ──


def _candidate_out(charity, access: OrphanAccess, candidate, view: View) -> dict:
    child = Beneficiary.objects.filter(charity=charity, id=candidate.beneficiary_id).select_related("household").first()
    orphan = OrphanFile.objects.filter(id=candidate.orphan_id).first() if candidate.orphan_id else None
    by = [reason if reason != "id_number" or access.sees_identity else "protected" for reason in candidate.by]
    return {
        "beneficiary_id": candidate.beneficiary_id,
        "orphan_id": orphan.id if orphan else None,
        "file_number": orphan.file_number if orphan else "",
        "full_name": child.full_name if child else "",
        "birth_date": child.date_of_birth if child else None,
        "household_code": child.household.code if child and child.household_id else "",
        "by": by,
    }


def _log_id_lookup(charity, access: OrphanAccess) -> None:
    OrphanAccessLog.objects.create(
        charity=charity, user_id=access.user_id, user_ref=access.user_id, action=OrphanAccessLog.Action.ID_LOOKUP
    )


def duplicate_check_sync(charity, access: OrphanAccess, data: dict) -> list[dict]:
    access.require_full()
    view = view_for(charity, access)
    household_id = data.get("household_id")
    if household_id and not BeneficiaryHousehold.objects.filter(charity=charity, id=household_id).exists():
        _refuse(INVALID_REFERENCE)
    if (
        data.get("beneficiary_id")
        and not Beneficiary.objects.filter(charity=charity, id=data["beneficiary_id"]).exists()
    ):
        _refuse(INVALID_REFERENCE)
    if data.get("beneficiary_id") and not household_id:
        household_id = (
            Beneficiary.objects.filter(charity=charity, id=data["beneficiary_id"])
            .values_list("household_id", flat=True)
            .first()
        )
    # Without the identity permission an ID number is no search key (no reverse lookup of a person by number).
    id_number = (data.get("id_number") or "") if access.has("identity") else ""
    if id_number:
        _log_id_lookup(charity, access)
    found = duplicates.find(
        charity.id,
        id_number=id_number,
        household_id=household_id,
        birth_date=data.get("date_of_birth"),
        full_name=f"{data.get('first_name', '')} {data.get('last_name', '')}",
        exclude_beneficiary_id=data.get("beneficiary_id"),
        # The create's rule for a new child in a new household: what this person entered in the last minutes.
        recent_by=None if data.get("beneficiary_id") or household_id else access.user_id,
        now=timezone.now(),
    )
    return [_candidate_out(charity, access, candidate, view) for candidate in found]


# ── writing ──


def _ensure_worker(charity, worker_id) -> None:
    if worker_id:
        ensure_member_users_sync(charity.id, [worker_id])


def _value(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _care_snapshot(orphan: OrphanFile) -> dict:
    return {name: _value(getattr(orphan, name)) for name in CARE_FIELDS}


def _apply_fields(orphan: OrphanFile, data: dict, today: date) -> list[dict]:
    """Set the sent fields; answer [{field, before, after}] for those that changed."""
    changes = []
    for name in EDITABLE:
        if name not in data:
            continue
        value = data[name]
        field = orphan._meta.get_field(name)
        if value is None and not field.null:
            # `null` resets a field that cannot be empty to its default (a parent's status to `unknown`, its
            # verification to `unverified`), never to "" outside its choices.
            value = field.get_default()
        before = getattr(orphan, name)
        if before != value:
            setattr(orphan, name, value)
            changes.append({"field": name, "before": _value(before), "after": _value(value)})
    if "responsible_worker_id" in data and orphan.responsible_worker_id != data["responsible_worker_id"]:
        changes.append(
            {
                "field": "responsible_worker",
                "before": str(orphan.responsible_worker_id or ""),
                "after": str(data["responsible_worker_id"] or ""),
            }
        )
        orphan.responsible_worker_id = data["responsible_worker_id"]
    changes += _apply_waiting_list(orphan, data, today)
    new_class = classify.orphan_class(orphan.father_status, orphan.mother_status)
    if new_class != orphan.orphan_class:
        changes.append({"field": "orphan_class", "before": orphan.orphan_class, "after": new_class})
        orphan.orphan_class = new_class
    return changes


# Files a decision accepted: only they may be on the waiting list.
ACCEPTED = (c.ProgramStatus.ACTIVE, c.ProgramStatus.SUSPENDED)


def _apply_waiting_list(orphan: OrphanFile, data: dict, today: date) -> list[dict]:
    """Editors put an accepted file on the waiting list or take it off. A file not accepted yet never waits (409): the
    accept decision puts it on the list, and its waiting time starts that day."""
    wanted, before = data.get("on_waiting_list"), orphan.waiting_since
    if wanted is None or wanted == (before is not None):
        return []
    if wanted and orphan.status not in ACCEPTED:
        _refuse("error.orphans.not_accepted_yet", 409)
    orphan.waiting_since = today if wanted else None
    return [{"field": "waiting_since", "before": _value(before), "after": _value(orphan.waiting_since)}]


def _apply_child(child: Beneficiary, data: dict | None) -> list[dict]:
    if not data:
        return []
    changes = []
    for name in CHILD_FIELDS:
        if name in data and getattr(child, name) != data[name]:
            changes.append(
                {"field": f"child.{name}", "before": _value(getattr(child, name)), "after": _value(data[name])}
            )
            setattr(child, name, data[name])
    if changes:
        child.save()
    return changes


def _apply_identity(orphan: OrphanFile, data: dict | None, access: OrphanAccess) -> list[dict]:
    if not data:
        return []
    if not access.has("identity"):
        _refuse("error.orphans.identity_forbidden", 403)
    identity, _ = OrphanIdentity.objects.get_or_create(orphan=orphan)
    changed = []
    for name, value in data.items():
        if value is None:
            continue
        value = duplicates.normalize_id(value) if name == "id_number" else value.strip()
        if getattr(identity, name) != value:
            setattr(identity, name, value)
            changed.append({"field": f"identity.{name}", "hidden": True})
    if changed:
        identity.save()
    return changed


def _apply_health(orphan: OrphanFile, data: dict | None, access: OrphanAccess) -> list[dict]:
    if not data:
        return []
    if not access.has("health"):
        _refuse("error.orphans.health_forbidden", 403)
    health, _ = OrphanHealth.objects.get_or_create(orphan=orphan)
    changed = []
    for name, value in data.items():
        if value is None:
            continue
        if getattr(health, name) != value:
            setattr(health, name, value)
            changed.append({"field": f"health.{name}", "hidden": True})
    if changed:
        health.save()
    return changed


def checked_custom(charity_id, data: dict, access: OrphanAccess) -> tuple[dict, dict]:
    """The sent `custom` / `household_custom` values checked against the organization's definitions
    (a sensitive one needs `orphans.identity`). Raises the refusal as an HTTP error."""
    try:
        file_values = cf.checked(charity_id, cf.FILE, data.get("custom") or {}, sees_identity=access.sees_identity)
        household_values = cf.checked(
            charity_id, cf.HOUSEHOLD, data.get("household_custom") or {}, sees_identity=access.sees_identity
        )
    except cf.Refused as refused:
        _refuse(refused.code, refused.status)
    return file_values, household_values


def _household_for_create(charity, user, data: dict, child: Beneficiary | None) -> BeneficiaryHousehold:
    from api.beneficiaries import services as beneficiary_services

    if data.get("household_id"):
        household = BeneficiaryHousehold.objects.filter(charity=charity, id=data["household_id"]).first()
        if household is None:
            _refuse(INVALID_REFERENCE)
        if child is not None and child.household_id and child.household_id != household.id:
            _refuse("error.orphans.household_mismatch")
        return household
    if child is not None and child.household_id:
        return child.household
    if data.get("household"):
        created = beneficiary_services._create_household_sync(charity, user, dict(data["household"]))
        return BeneficiaryHousehold.objects.get(id=created["id"])
    _refuse("error.orphans.household_required")


def _child_for_create(charity, data: dict) -> Beneficiary | None:
    if data.get("beneficiary_id") and data.get("child"):
        _refuse("error.orphans.child_ambiguous")
    if not data.get("beneficiary_id"):
        if not data.get("child"):
            _refuse("error.orphans.child_required")
        return None
    child = Beneficiary.objects.filter(charity=charity, id=data["beneficiary_id"]).select_related("household").first()
    if child is None:
        _refuse(INVALID_REFERENCE)
    if OrphanFile.objects.filter(child=child).exists():
        _refuse("error.orphans.already_has_file", 409)
    return child


def _new_child(charity, user, household: BeneficiaryHousehold, data: dict, source: str) -> Beneficiary:
    from api.beneficiaries import services as beneficiary_services

    payload = {
        "first_name": data["first_name"].strip(),
        "last_name": (data.get("last_name") or "").strip(),
        "gender": data.get("gender") or "",
        "date_of_birth": data.get("date_of_birth"),
        "notes": (data.get("notes") or "").strip(),
        "household_id": household.id,
        "relation": "child",
        "community": household.community,
        "source": source,
    }
    created = beneficiary_services._create_beneficiary_sync(charity, user, payload)
    return Beneficiary.objects.get(id=created["id"])


def create_file(
    charity, user, access: OrphanAccess, data: dict, *, source: str = "manual", batch=None, today: date | None = None
) -> OrphanFile:
    """Make one file (a new child or an existing beneficiary; an existing or a new household). Call inside
    `transaction.atomic()`; the import calls it row by row."""
    today = today or charity_today(charity)
    if data.get("identity") and not access.has("identity"):
        # Before the duplicate guard: without the permission an ID number must not become a search key (a 409 for a
        # known number and a 403 for an unknown one would be a reverse lookup).
        _refuse("error.orphans.identity_forbidden", 403)
    if data.get("health") and not access.has("health"):
        _refuse("error.orphans.health_forbidden", 403)
    custom_file, custom_household = checked_custom(charity.id, data, access)
    # The settings row is locked before the duplicate guard: a second create of the same child (a double tap) waits
    # here and its guard then sees the first one's committed child; the existing-beneficiary check likewise.
    settings = codes.locked_settings(charity)
    _ensure_worker(charity, data.get("responsible_worker_id"))
    child = _child_for_create(charity, data)
    household = _household_for_create(charity, user, data, child)
    child_data = data.get("child") or {}
    if not data.get("duplicates_confirmed"):
        found = duplicates.find(
            charity.id,
            id_number=(data.get("identity") or {}).get("id_number") or "",
            household_id=household.id,
            birth_date=child.date_of_birth if child else child_data.get("date_of_birth"),
            full_name=child.full_name
            if child
            else f"{child_data.get('first_name', '')} {child_data.get('last_name', '')}",
            exclude_beneficiary_id=child.id if child else None,
            # A new child in a new household from the create screen: also the same person's entry of the last
            # minutes. A form sent twice with a new household each time never shares a household, so the household
            # rule cannot see it (an existing household is the household rule's).
            recent_by=user.id if child is None and source == "manual" and not data.get("household_id") else None,
            now=timezone.now(),
        )
        if found:
            _refuse("error.orphans.possible_duplicate", 409)
    if child is None:
        child = _new_child(charity, user, household, child_data, "import" if source == "import" else "manual")
    elif child.household_id is None:
        child.household = household
        child.save(update_fields=["household", "updated_at"])

    orphan = OrphanFile(
        charity=charity,
        child=child,
        household=household,
        file_number=codes.next_file_number(settings),
        created_by=user,
        import_batch=batch,
        client_uuid=data.get("client_uuid") if source == "manual" else None,
    )
    changes = _apply_fields(orphan, data, today)
    changes += cf.apply_file(orphan, custom_file)
    orphan.intake_date = orphan.intake_date or today
    if orphan.next_visit_date is None:
        orphan.next_visit_date = classify.add_months(orphan.intake_date, settings.visit_interval_months)
        if source == "import" and orphan.next_visit_date < today:
            # A child taken in years ago in the old system is not overdue on import day: the visits start now.
            orphan.next_visit_date = classify.add_months(today, settings.visit_interval_months)
    if orphan.planned_exit_date is None:
        orphan.planned_exit_date = classify.planned_exit_date(child.date_of_birth, settings)
        orphan.planned_exit_route = orphan.planned_exit_route or (
            c.ExitRoute.AGE_LIMIT if orphan.planned_exit_date else ""
        )
    # A new file joining a household that already has values never overwrites them (a sibling's file holds them).
    # Written before the file, so an import's rollback sees the values as older than its last file (its own).
    changes += cf.apply_household(charity.id, household.id, custom_household, only_empty=True)
    orphan.save()
    hidden = _apply_identity(orphan, data.get("identity"), access) + _apply_health(orphan, data.get("health"), access)
    book_source = OrphanChange.Source.IMPORT if source == "import" else OrphanChange.Source.MANUAL
    OrphanChange.objects.create(
        orphan=orphan, action="created", fields=changes + hidden, source=book_source, changed_by=user
    )
    OrphanStatusLog.objects.create(orphan=orphan, to_status=orphan.status, changed_by=user, note="")
    if any(orphan_value for orphan_value in _care_snapshot(orphan).values()):
        OrphanCareChange.objects.create(orphan=orphan, before={}, after=_care_snapshot(orphan), changed_by=user)
    return orphan


def _made_with_key(charity, user, client_uuid) -> OrphanFile | None:
    """The file this create key already made. The key of a file someone else made is
    a 409 that names nothing."""
    if not client_uuid:
        return None
    made = OrphanFile.objects.filter(charity=charity, client_uuid=client_uuid).first()
    if made is not None and made.created_by_id != user.id:
        _refuse("error.orphans.duplicate_key", 409)
    return made


def create_sync(charity, user, access: OrphanAccess, data: dict) -> tuple[dict, bool]:
    """(the file, made now). The same `client_uuid` again answers the file the first request made (made now: false),
    whatever the body: a retried request, a second tap, a form sent again after a timeout."""
    if not (access.full_view and access.has("edit")):
        # A field worker edits the files given to them; opening a new file is the programme team's.
        _refuse("error.orphans.edit_forbidden", 403)
    key = data.get("client_uuid")
    try:
        with transaction.atomic():
            # Under the settings row lock, as the duplicate guard: a second request with the same key waits for the
            # first and then finds its file.
            codes.locked_settings(charity)
            made = _made_with_key(charity, user, key)
            if made is not None:
                return _created_body(charity, access, made.id), False
            orphan = create_file(charity, user, access, data)
    except IntegrityError:
        # The key's unique constraint: the other request stored it first.
        made = _made_with_key(charity, user, key)
        if made is None:
            raise
        return _created_body(charity, access, made.id), False
    return _created_body(charity, access, orphan.id), True


def _created_body(charity, access: OrphanAccess, orphan_id) -> dict:
    """The file as a create answers it — the first time and on a replay alike — with its intake warnings (never
    blocks: the decider sees them again when the file is submitted)."""
    body = detail_sync(charity, access, orphan_id)
    body["warnings"] = [
        code
        for code, shown in (
            ("age_out_of_intake_range", body.get("age_in_intake_range") is False),
            ("class_not_accepted", body.get("class_accepted") is False),
        )
        if shown
    ]
    return body


def _follow_birth_date(orphan: OrphanFile, child: Beneficiary, data: dict, settings) -> list[dict]:
    """A corrected birth date moves the planned exit when it is the age-limit exit the system worked out; a date
    someone typed for another route (a scholarship transfer) stays."""
    if "planned_exit_date" in data or orphan.planned_exit_route not in ("", c.ExitRoute.AGE_LIMIT):
        return []
    changes = []
    exit_date = classify.planned_exit_date(child.date_of_birth, settings)
    if exit_date != orphan.planned_exit_date:
        before = orphan.planned_exit_date
        orphan.planned_exit_date = exit_date
        changes.append({"field": "planned_exit_date", "before": _value(before), "after": _value(exit_date)})
    route = c.ExitRoute.AGE_LIMIT if exit_date else orphan.planned_exit_route
    if route != orphan.planned_exit_route and "planned_exit_route" not in data:
        changes.append({"field": "planned_exit_route", "before": orphan.planned_exit_route, "after": route})
        orphan.planned_exit_route = route
    return changes


def update_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    today = charity_today(charity)
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        if "responsible_worker_id" in data and not access.has("edit"):
            _refuse("error.orphans.edit_forbidden", 403)  # a field worker does not hand files on
        _ensure_worker(charity, data.get("responsible_worker_id"))
        custom_file, custom_household = checked_custom(charity.id, data, access)
        care_before = _care_snapshot(orphan)
        child = Beneficiary.objects.get(id=orphan.child_id)
        old_birth = child.date_of_birth
        changes = _apply_child(child, data.get("child"))
        changes += _apply_fields(orphan, data, today)
        changes += cf.apply_file(orphan, custom_file)
        if child.date_of_birth != old_birth:
            changes += _follow_birth_date(orphan, child, data, codes.settings_for(charity))
        orphan.save()
        changes += cf.apply_household(charity.id, orphan.household_id, custom_household)
        changes += _apply_identity(orphan, data.get("identity"), access)
        changes += _apply_health(orphan, data.get("health"), access)
        care_after = _care_snapshot(orphan)
        if care_after != care_before:
            OrphanCareChange.objects.create(
                orphan=orphan,
                before=care_before,
                after=care_after,
                reason=(data.get("care_change_reason") or "").strip(),
                changed_by=user,
            )
        if changes:
            OrphanChange.objects.create(orphan=orphan, action="updated", fields=changes, changed_by=user)
    return detail_sync(charity, access, orphan_id)


def status_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    """A door into the four-eyes workflow (`apps.orphans.workflow.request_status`): it submits,
    proposes or decides the pending decision — never writes a status itself, so the preparer cannot approve their
    own change here either."""
    from apps.orphans import workflow

    access.require_full()
    access.require("decide")
    with domain():
        decision, step = workflow.request_status(
            charity,
            orphan_id,
            user,
            access,
            status=data["status"],
            reason=(data.get("reason") or "").strip(),
            note=(data.get("note") or "").strip(),
        )
    body = detail_sync(charity, access, orphan_id)
    body["workflow"] = {"step": step, "decision_id": decision.id}
    return body


DELETABLE = (c.ProgramStatus.CANDIDATE, c.ProgramStatus.NOT_ELIGIBLE)


def delete_sync(charity, user, access: OrphanAccess, orphan_id) -> None:
    """A file opened by mistake: only while a candidate (or not eligible). The child stays a beneficiary; the file
    number is never handed out again.

    A record of another module that holds the file (RESTRICT or PROTECT) refuses the delete with the neutral
    409 `file_in_use`, never naming what holds it."""
    access.require_full()
    access.require("edit")
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        if orphan.status not in DELETABLE:
            _refuse("error.orphans.not_deletable", 409)
        try:
            orphan.delete()
        except ProtectedError, RestrictedError:
            _refuse("error.orphans.file_in_use", 409)


# ── books ──


def _who(user) -> dict | None:
    return {"id": user.id, "name": user.full_name} if user is not None else None


# Book fields that keep a user id (the responsible worker): the book answers the person's name beside it.
PERSON_FIELDS = frozenset({"responsible_worker"})


def _user_names(charity, ids) -> dict[str, str]:
    """Names of the people among `ids` with a membership in this organization (any status): a book row only ever
    holds members (`_ensure_worker`), and a name is never looked up in another organization."""
    from django.contrib.auth import get_user_model

    valid = []
    for value in ids:
        try:
            valid.append(UUID(str(value)))
        except ValueError:
            continue
    if not valid:
        return {}
    users = get_user_model().objects.filter(id__in=valid, memberships__charity=charity).distinct()
    return {str(user.id): user.full_name for user in users}


def _named_fields(charity, rows) -> list[list[dict]]:
    """Each change row's fields; a person field gets `before_name` / `after_name` (the book is full view only)."""
    ids = {
        f.get(side)
        for row in rows
        for f in row.fields
        if f.get("field") in PERSON_FIELDS
        for side in ("before", "after")
        if f.get(side)
    }
    names = _user_names(charity, ids)
    # A custom field's entry gets the field's label now (renamed since: the new label).
    defined = {cf.book_field(d): d for d in cf.by_key(charity.id).values()}

    def named(field: dict) -> dict:
        if (definition := defined.get(field.get("field"))) is not None:
            if definition.sensitive:  # turned sensitive since: older entries keep their values, never shown
                field = {k: v for k, v in field.items() if k not in ("before", "after")} | {"hidden": True}
            return {**field, "label": definition.label}
        if field.get("field") not in PERSON_FIELDS:
            return field
        return {
            **field,
            "before_name": names.get(str(field.get("before") or "")),
            "after_name": names.get(str(field.get("after") or "")),
        }

    return [[named(f) for f in row.fields] for row in rows]


def books_sync(charity, access: OrphanAccess, orphan_id) -> dict:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    changes = list(orphan.changes.select_related("changed_by")[:200])
    return {
        "changes": [
            {
                "action": row.action,
                "fields": fields,
                "source": row.source,
                "by": _who(row.changed_by),
                "at": row.changed_at,
            }
            for row, fields in zip(changes, _named_fields(charity, changes), strict=True)
        ],
        "care": [
            {
                "before": row.before,
                "after": row.after,
                "reason": row.reason,
                "by": _who(row.changed_by),
                "at": row.changed_at,
            }
            for row in orphan.care_changes.select_related("changed_by")
        ],
        "status": [
            {
                "from_status": row.from_status,
                "to_status": row.to_status,
                "reason": row.reason,
                "note": row.note,
                "by": _who(row.changed_by),
                "at": row.changed_at,
            }
            for row in orphan.status_log.select_related("changed_by")
        ],
    }


CLOSED_STATUSES = (c.ProgramStatus.EXITED, c.ProgramStatus.NOT_ELIGIBLE)


def open_items_sync(charity, access: OrphanAccess, *, only_ids=None) -> list[dict]:
    """Every open file (not exited, not refused) with a missing / expired / expiring document or a
    missing consent. `only_ids` narrows it to some files (the import counts its own)."""
    access.require_full()
    view = view_for(charity, access)
    out = []
    qs = file_qs(charity).exclude(status__in=CLOSED_STATUSES)
    if only_ids is not None:
        qs = qs.filter(id__in=only_ids)
    for orphan in _with_books(qs).order_by("file_number"):
        problems = _problems(orphan, view.today)
        if problems["documents"] or problems["consents"]:
            out.append(
                {
                    "id": orphan.id,
                    "file_number": orphan.file_number,
                    "full_name": orphan.child.full_name,
                    "status": orphan.status,
                    "responsible_worker": _who(orphan.responsible_worker),
                    "documents": problems["documents"],
                    "consents": problems["consents"],
                }
            )
    return out


def access_log_sync(charity, access: OrphanAccess, orphan_id=None, limit: int = 100) -> list[dict]:
    """`orphans.settings` holders read every row; identity holders a file's rows; anyone else their own rows."""
    rows = OrphanAccessLog.objects.filter(charity=charity).select_related("user")
    if orphan_id:
        if not (access.has("settings") or access.sees_identity):
            rows = rows.filter(user_ref=access.user_id)
        rows = rows.filter(orphan_ref=orphan_id)
    elif not access.has("settings"):
        rows = rows.filter(user_ref=access.user_id)
    limit = max(1, min(limit, 500))
    return [
        {
            "id": row.id,
            "orphan_id": row.orphan_ref,
            "file_number": row.file_number,
            "user": _who(row.user),
            "action": row.action,
            "detail": row.detail,
            "at": row.at,
        }
        for row in rows[:limit]
    ]
