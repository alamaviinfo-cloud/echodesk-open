"""Service layer for the beneficiary module (sync helpers + async wrappers)."""

import csv
import io
from datetime import date, datetime, timezone

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Avg, Count, Exists, OuterRef, ProtectedError, Q, Subquery, Sum
from fastapi import HTTPException

from api.beneficiaries.privacy import SENSITIVE_WRITE_FORBIDDEN
from api.common_schemas import model_update_fields
from apps.beneficiaries.models import (
    Beneficiary,
    BeneficiaryFeedback,
    BeneficiaryHousehold,
    BeneficiaryNote,
    BeneficiaryStatusLog,
    Distribution,
)
from apps.beneficiaries.sensitive import BENEFICIARY_FIELDS
from apps.common.spreadsheet import safe_row, save_workbook
from apps.orphans.duplicates import normalize_id, report_second_records
from apps.orphans.shield import visible

GENDERS = {"male", "female", "other", ""}
VULNS = {"none", "orphan", "widow", "disabled", "elderly", "chronic", "single_parent", "unaccompanied_minor"}

# Map common import header variants → our field names.
HEADER_MAP = {
    "first name": "first_name",
    "ad": "first_name",
    "isim": "first_name",
    "name": "first_name",
    "last name": "last_name",
    "soyad": "last_name",
    "surname": "last_name",
    "gender": "gender",
    "cinsiyet": "gender",
    "date of birth": "date_of_birth",
    "dob": "date_of_birth",
    "dogum tarihi": "date_of_birth",
    "doğum tarihi": "date_of_birth",
    "community": "community",
    "nationality": "community",
    "uyruk": "community",
    "topluluk": "community",
    "national id": "national_id_number",
    "id number": "national_id_number",
    "kimlik": "national_id_number",
    "kimlik no": "national_id_number",
    "phone": "phone",
    "telefon": "phone",
    "vulnerability": "vulnerability",
    "kirilganlik": "vulnerability",
    "kırılganlık": "vulnerability",
    "relation": "relation",
    "iliski": "relation",
    "ilişki": "relation",
    "household": "household_code",
    "household code": "household_code",
    "family": "household_code",
    "hane": "household_code",
    "aile": "household_code",
    "aile kodu": "household_code",
    "head": "household_head",
    "household head": "household_head",
    "hane reisi": "household_head",
    "reis": "household_head",
}

# Allowed beneficiary status transitions — source of truth for the archive workflow.
# Any active status can move to ARCHIVED; ARCHIVED can be restored to any active one.
TRANSITION_GRAPH: dict[str, set[str]] = {
    Beneficiary.Status.REGISTERED: {
        Beneficiary.Status.VERIFIED,
        Beneficiary.Status.SERVED,
        Beneficiary.Status.INACTIVE,
        Beneficiary.Status.ARCHIVED,
    },
    Beneficiary.Status.VERIFIED: {
        Beneficiary.Status.REGISTERED,
        Beneficiary.Status.SERVED,
        Beneficiary.Status.INACTIVE,
        Beneficiary.Status.ARCHIVED,
    },
    Beneficiary.Status.SERVED: {
        Beneficiary.Status.VERIFIED,
        Beneficiary.Status.INACTIVE,
        Beneficiary.Status.ARCHIVED,
    },
    Beneficiary.Status.INACTIVE: {
        Beneficiary.Status.REGISTERED,
        Beneficiary.Status.VERIFIED,
        Beneficiary.Status.SERVED,
        Beneficiary.Status.ARCHIVED,
    },
    Beneficiary.Status.ARCHIVED: {
        Beneficiary.Status.REGISTERED,
        Beneficiary.Status.VERIFIED,
        Beneficiary.Status.SERVED,
        Beneficiary.Status.INACTIVE,
    },
}

STATUS_TIMESTAMP_FIELD = {
    Beneficiary.Status.VERIFIED: "verified_at",
    Beneficiary.Status.ARCHIVED: "leaved_at",
}


def _age(dob):
    if not dob:
        return None
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def _gen_code(charity_id, model, prefix):
    year = date.today().year
    n = model.objects.filter(charity_id=charity_id).count() + 1
    return f"{prefix}-{year}-{n:04d}"


def birth_years(beneficiaries) -> dict:
    """{beneficiary id: birth year}: the date of birth, else the year a household assessment's roster last gave
    (one query for the lot). A person opened from a roster row has no date of birth: no made-up 1 January."""
    from api.assessments.roster import _birth_years

    return _birth_years(list(beneficiaries))


def _birth_fields(b: Beneficiary, years: dict | None) -> dict:
    if b.date_of_birth:
        return {"birth_year": b.date_of_birth.year, "age_estimated": False, "age": _age(b.date_of_birth)}
    year = (years if years is not None else birth_years([b])).get(b.id)
    if year is None:
        return {"birth_year": None, "age_estimated": False, "age": None}
    return {"birth_year": year, "age_estimated": True, "age": date.today().year - year}


def serialize_beneficiary(b: Beneficiary, years: dict | None = None) -> dict:
    """`years`: `birth_years()` of a page or a household, so a list reads the roster years in one query."""
    return {
        "id": b.id,
        "household_id": b.household_id,
        "code": b.code,
        "first_name": b.first_name,
        "last_name": b.last_name,
        "full_name": b.full_name,
        "date_of_birth": b.date_of_birth,
        **_birth_fields(b, years),
        "gender": b.gender,
        "relation": b.relation,
        "is_head": b.is_head,
        "community": b.community,
        "national_id_number": b.national_id_number,
        "document_type": b.document_type,
        "phone": b.phone,
        "marital_status": b.marital_status,
        "language": b.language,
        "vulnerability": b.vulnerability,
        "disability_type": b.disability_type,
        "source": b.source,
        "tags": b.tags or [],
        "status": b.status,
        "leaved_at": b.leaved_at,
        "leaved_reason": b.leaved_reason,
        "notes": b.notes,
        "consent_data_at": b.consent_data_at,
        "created_at": b.created_at,
        "updated_at": b.updated_at,
    }


def serialize_household(h: BeneficiaryHousehold, members=None) -> dict:
    member_count = h._member_count if hasattr(h, "_member_count") else visible(h.members.all()).count()
    data = {
        "id": h.id,
        "code": h.code,
        "head_name": h.head_name,
        "phone": h.phone,
        "email": h.email,
        "community": h.community,
        "address": h.address,
        "district": h.district,
        "city": h.city,
        "country": h.country,
        "family_size": h.family_size,
        "is_refugee": h.is_refugee,
        "female_headed": h.female_headed,
        "income_level": h.income_level,
        "shelter_type": h.shelter_type,
        "status": h.status,
        "member_count": member_count,
        "notes": h.notes,
        "created_at": h.created_at,
        "updated_at": h.updated_at,
    }
    if members is not None:
        members = list(members)
        years = birth_years(members)
        data["members"] = [serialize_beneficiary(m, years) for m in members]
    return data


# ── Individuals ──


def _list_beneficiaries_sync(charity_id, filters) -> dict:
    qs = visible(Beneficiary.objects.filter(charity_id=charity_id))
    if filters.get("household_id"):
        qs = qs.filter(household_id=filters["household_id"])
    if filters.get("community"):
        qs = qs.filter(community__iexact=filters["community"])
    if filters.get("vulnerability"):
        qs = qs.filter(vulnerability=filters["vulnerability"])
    if filters.get("possible_duplicates"):
        same = Beneficiary.objects.filter(
            charity_id=OuterRef("charity_id"), national_id_number=OuterRef("national_id_number")
        ).exclude(id=OuterRef("pk"))
        qs = qs.exclude(national_id_number="").filter(Exists(visible(same)))
    if filters.get("status"):
        qs = qs.filter(status=filters["status"])
    elif filters.get("archived") is True:
        qs = qs.filter(status=Beneficiary.Status.ARCHIVED)
    elif filters.get("archived") is False:
        qs = qs.exclude(status=Beneficiary.Status.ARCHIVED)
    if filters.get("q"):
        q = filters["q"]
        match = Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(code__icontains=q)
        # Matching on hidden values would let people without view_sensitive guess them; a caller that does not say
        # gets no such match.
        if filters.get("sensitive_search", False):
            match |= Q(phone__icontains=q) | Q(national_id_number__icontains=q)
        qs = qs.filter(match)
    count = qs.count()
    offset, limit = filters.get("offset", 0), filters.get("limit", 50)
    page = list(qs[offset : offset + limit])
    years = birth_years(page)
    rows = [serialize_beneficiary(b, years) for b in page]
    return {"count": count, "results": rows}


async def list_beneficiaries(charity_id, filters):
    return await sync_to_async(_list_beneficiaries_sync)(charity_id, filters)


def _term_match(term: str, sensitive_search: bool) -> Q:
    match = (
        Q(first_name__icontains=term)
        | Q(last_name__icontains=term)
        | Q(code__icontains=term)
        | Q(household__code__icontains=term)
    )
    # Matching on hidden values would let people without view_sensitive guess them.
    if sensitive_search:
        match |= Q(phone__icontains=term) | Q(national_id_number__icontains=term)
    return match


def _lookup_annotations() -> dict:
    """Last aid to the person or their household, and the household's size."""
    # Aid recorded on a hidden child is no aid of their household here either.
    aid = (
        visible(Distribution.objects.filter(status=Distribution.Status.DISTRIBUTED), prefix="beneficiary__")
        .filter(Q(beneficiary=OuterRef("pk")) | Q(household_id=OuterRef("household_id")))
        .order_by("-distributed_at", "-created_at")
    )
    return {
        "last_aid_at": Subquery(aid.values("distributed_at")[:1]),
        "last_aid_type": Subquery(aid.values("aid_type")[:1]),
        "household_members": _members_count("household__members", distinct=True),
    }


def _members_count(path: str = "members", **extra):
    """Members of a household as this request may see them: a child with an orphan file is not counted for anyone
    the shield hides them from (a count one higher than the list would give the child away)."""
    from apps.orphans.shield import children_visible

    if children_visible():
        return Count(path, **extra)
    return Count(path, filter=Q(**{f"{path}__orphan_file__isnull": True}), **extra)


def _lookup_row(b: Beneficiary) -> dict:
    household = b.household
    return {
        "id": b.id,
        "code": b.code,
        "full_name": b.full_name,
        "age": _age(b.date_of_birth),
        "gender": b.gender,
        "status": b.status,
        "phone": b.phone,
        "household_id": b.household_id,
        "household_code": household.code if household else "",
        "household_head_name": household.head_name if household else "",
        "household_member_count": (household.family_size or b.household_members) if household else None,
        "last_aid_at": b.last_aid_at,
        "last_aid_type": b.last_aid_type or "",
    }


def _lookup_beneficiaries_sync(charity_id, q: str, sensitive_search: bool, limit: int) -> dict:
    qs = visible(Beneficiary.objects.filter(charity_id=charity_id)).select_related("household")
    # Every word must match somewhere, so "Ayşe Yıl" finds Ayşe Yılmaz.
    for term in q.split():
        qs = qs.filter(_term_match(term, sensitive_search))
    count = qs.count()
    rows = qs.annotate(**_lookup_annotations()).order_by("-created_at")[:limit]
    return {"count": count, "results": [_lookup_row(b) for b in rows]}


async def lookup_beneficiaries(charity_id, q: str, sensitive_search: bool, limit: int) -> dict:
    return await sync_to_async(_lookup_beneficiaries_sync)(charity_id, q, sensitive_search, limit)


def _require_charity_records(charity, data: dict) -> None:
    """404 when a linked id in `data` (beneficiary, household, member) is not this charity's.

    Ids come from the client; another charity's record is treated exactly like a missing one so nothing about it
    is revealed or linked. Members are checked by charity only, so records handled by someone who has since left
    stay editable.
    """
    from apps.tenants.models import Membership

    checks = (
        ("beneficiary_id", Beneficiary, "error.beneficiaries.not_found"),
        ("household_id", BeneficiaryHousehold, "error.beneficiaries.not_found"),
        ("distributed_by_id", Membership, "error.beneficiaries.member_not_found"),
        ("assigned_to_id", Membership, "error.beneficiaries.member_not_found"),
    )
    for field, model, error_code in checks:
        record_id = data.get(field)
        qs = model.objects.filter(id=record_id, charity=charity)
        if model is Beneficiary:
            # A child with an orphan file is a missing record for whoever may not see it (apps/orphans/shield.py):
            # no aid record or feedback is filed under the child from here.
            qs = visible(qs)
        if record_id and not qs.exists():
            raise HTTPException(status_code=404, detail=error_code)


def _create_beneficiary_sync(charity, user, data: dict) -> dict:
    _require_charity_records(charity, data)
    data["code"] = _gen_code(charity.id, Beneficiary, "B")
    if data.pop("consent_data", False):
        data["consent_data_at"] = datetime.now(timezone.utc)
    with transaction.atomic():
        b = Beneficiary.objects.create(charity=charity, created_by=user, **data)
        # The answer never says that the ID number belongs to a hidden child; the child's own team gets a task.
        report_second_records(charity, [b], user=user)
    return serialize_beneficiary(b)


async def create_beneficiary(charity, user, data):
    return await sync_to_async(_create_beneficiary_sync)(charity, user, data)


def _refuse_archiving_a_child_with_an_open_file(b: Beneficiary, to_status) -> None:
    """A child's place in the orphan programme is the file's status (exited, not eligible…): archiving the beneficiary
    record from here while the file is open would leave the two saying different things. The file is closed in the
    orphan module first. Only reached by someone who may see the child (`visible()` answered 404 to anyone else)."""
    from apps.orphans import shield

    if to_status == Beneficiary.Status.ARCHIVED and b.status != to_status and shield.child_has_open_file(b.id):
        raise HTTPException(status_code=409, detail=shield.CHILD_HAS_FILE)


def _update_beneficiary_sync(charity, beneficiary_id, data: dict, user=None):
    b = visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).first()
    if not b:
        return None
    _refuse_archiving_a_child_with_an_open_file(b, data.get("status"))
    _require_charity_records(charity, data)
    # The same number typed another way is no new match: a task the child's team closed stays closed.
    number_changed = normalize_id(data.get("national_id_number", b.national_id_number)) != normalize_id(
        b.national_id_number
    )
    for k, v in data.items():
        setattr(b, k, v)
    with transaction.atomic():
        b.save(update_fields=model_update_fields(Beneficiary, data.keys()))
        if number_changed:
            report_second_records(charity, [b], user=user)
    return serialize_beneficiary(b)


async def update_beneficiary(charity, beneficiary_id, data, user=None):
    return await sync_to_async(_update_beneficiary_sync)(charity, beneficiary_id, data, user)


async def delete_beneficiary(charity, beneficiary_id) -> bool:
    from django.db.models import RestrictedError

    def _delete() -> bool:
        with transaction.atomic():
            found = visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).first()
            if found is None:
                return False  # a child the shield hides: nothing deleted, a 404 like any missing record
            return bool(found.delete()[0])

    try:
        return await sync_to_async(_delete)()
    except RestrictedError:
        # A child with an orphan file: the file is closed in the orphan module first.
        raise HTTPException(status_code=409, detail="error.orphans.child_has_file") from None


# ── Status transitions / archive ──


async def get_beneficiary_or_404(charity, beneficiary_id):
    b = await visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).afirst()
    if not b:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return b


def _possible_duplicate_ids(b: Beneficiary) -> list:
    """Others with the same ID number, among the people this request may see. An import or a new record never says
    that a hidden child has the number, so this is where someone who may see the child learns of the second record."""
    if not b.national_id_number:
        return []
    same = Beneficiary.objects.filter(charity_id=b.charity_id, national_id_number=b.national_id_number)
    return list(visible(same.exclude(id=b.id)).values_list("id", flat=True))


def _get_beneficiary_serialized_sync(charity, beneficiary_id):
    b = visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).first()
    return {**serialize_beneficiary(b), "possible_duplicate_ids": _possible_duplicate_ids(b)} if b else None


async def get_beneficiary_serialized(charity, beneficiary_id):
    return await sync_to_async(_get_beneficiary_serialized_sync)(charity, beneficiary_id)


def _transition_sync(charity_id, beneficiary_id, to_status: str, actor_id, note: str):
    with transaction.atomic():
        # The shield as on the record route: a child with an orphan file is a 404 for whoever may not see it. It
        # outer-joins the orphan file, which PostgreSQL refuses to lock: lock the beneficiary row alone.
        b = visible(
            Beneficiary.objects.select_for_update(of=("self",)).filter(id=beneficiary_id, charity_id=charity_id)
        ).first()
        if not b:
            raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
        from_status = b.status
        if to_status not in TRANSITION_GRAPH.get(from_status, set()):
            raise HTTPException(status_code=400, detail="error.beneficiaries.invalid_transition")
        _refuse_archiving_a_child_with_an_open_file(b, to_status)
        now = datetime.now(timezone.utc)
        ts_field = STATUS_TIMESTAMP_FIELD.get(to_status)
        if ts_field:
            setattr(b, ts_field, now)
        if to_status == Beneficiary.Status.ARCHIVED and note:
            b.leaved_reason = note
        # Restoring from ARCHIVED — clear the archive timestamp/reason.
        if from_status == Beneficiary.Status.ARCHIVED and to_status != Beneficiary.Status.ARCHIVED:
            b.leaved_at = None
            b.leaved_reason = ""
        b.status = to_status
        b.save()

        BeneficiaryStatusLog.objects.create(
            beneficiary=b,
            from_status=from_status,
            to_status=to_status,
            changed_by_id=actor_id,
            note=note,
        )
        return serialize_beneficiary(b)


async def transition_status(charity, beneficiary_id, to_status: str, actor, note: str = ""):
    return await sync_to_async(_transition_sync)(
        charity.id, beneficiary_id, to_status, actor.id if actor else None, note
    )


async def get_status_log(beneficiary):
    return [log async for log in beneficiary.status_log.select_related("changed_by").all()]


# ── Households ──


def _list_households_sync(charity_id, filters) -> dict:
    qs = BeneficiaryHousehold.objects.filter(charity_id=charity_id).annotate(_member_count=_members_count())
    if filters.get("community"):
        qs = qs.filter(community__iexact=filters["community"])
    if filters.get("status"):
        qs = qs.filter(status=filters["status"])
    if filters.get("q"):
        q = filters["q"]
        match = Q(head_name__icontains=q) | Q(code__icontains=q)
        if filters.get("sensitive_search", False):
            match |= Q(phone__icontains=q)
        qs = qs.filter(match)
    count = qs.count()
    offset, limit = filters.get("offset", 0), filters.get("limit", 50)
    rows = [serialize_household(h) for h in qs[offset : offset + limit]]
    return {"count": count, "results": rows}


async def list_households(charity_id, filters):
    return await sync_to_async(_list_households_sync)(charity_id, filters)


def _create_household_sync(charity, user, data: dict) -> dict:
    data["code"] = _gen_code(charity.id, BeneficiaryHousehold, "H")
    h = BeneficiaryHousehold.objects.create(charity=charity, created_by=user, **data)
    return serialize_household(h, members=[])


async def create_household(charity, user, data):
    return await sync_to_async(_create_household_sync)(charity, user, data)


def _update_household_sync(charity, household_id, data: dict):
    h = BeneficiaryHousehold.objects.filter(id=household_id, charity=charity).first()
    if not h:
        return None
    for k, v in data.items():
        setattr(h, k, v)
    h.save()
    return serialize_household(h)


async def update_household(charity, household_id, data):
    return await sync_to_async(_update_household_sync)(charity, household_id, data)


def _get_household_detail_sync(charity, household_id):
    h = BeneficiaryHousehold.objects.filter(id=household_id, charity=charity).first()
    if not h:
        return None
    members = list(visible(h.members.all()))
    h._member_count = len(members)
    return serialize_household(h, members=members)


async def get_household_detail(charity, household_id):
    return await sync_to_async(_get_household_detail_sync)(charity, household_id)


async def delete_household(charity, household_id) -> bool:
    from django.db.models import RestrictedError

    from apps.orphans import shield

    def _delete() -> bool:
        with transaction.atomic():
            return bool(BeneficiaryHousehold.objects.filter(id=household_id, charity=charity).delete()[0])

    try:
        return await sync_to_async(_delete)()
    except ProtectedError as exc:
        # Its needs assessment versions are append-only (apps/assessments, `on_delete=PROTECT`): they are deleted
        # first, never with the household.
        raise HTTPException(status_code=409, detail="error.beneficiaries.household_has_assessments") from exc
    except RestrictedError:
        # A child of the household has an orphan file (closed in the orphan module first); only someone who may see
        # orphan children is told so.
        code = shield.in_use_code(shield.children_visible(), "error.beneficiaries.household_in_use")
        raise HTTPException(status_code=409, detail=code) from None


# ── Case notes ──


def serialize_note(n: BeneficiaryNote) -> dict:
    return {
        "id": n.id,
        "note": n.note,
        "created_by_id": n.created_by_id,
        "created_by_name": n.created_by.full_name if (n.created_by_id and n.created_by) else "",
        "created_at": n.created_at,
    }


def _list_notes_sync(charity, beneficiary_id) -> list[dict] | None:
    if not visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).exists():
        return None
    qs = BeneficiaryNote.objects.filter(beneficiary_id=beneficiary_id).select_related("created_by")
    return [serialize_note(n) for n in qs]


async def list_notes(charity, beneficiary_id):
    return await sync_to_async(_list_notes_sync)(charity, beneficiary_id)


def _create_note_sync(charity, user, beneficiary_id, data: dict) -> dict:
    b = visible(Beneficiary.objects.filter(id=beneficiary_id, charity=charity)).first()
    if not b:
        raise HTTPException(status_code=404, detail="error.beneficiaries.not_found")
    return serialize_note(BeneficiaryNote.objects.create(beneficiary=b, note=data["note"], created_by=user))


async def create_note(charity, user, beneficiary_id, data):
    return await sync_to_async(_create_note_sync)(charity, user, beneficiary_id, data)


def _delete_note_sync(charity, user, beneficiary_id, note_id) -> bool:
    n = visible(
        BeneficiaryNote.objects.filter(id=note_id, beneficiary_id=beneficiary_id, beneficiary__charity=charity),
        prefix="beneficiary__",
    ).first()
    if not n:
        return False
    # Only the author may remove a case note; others with edit rights still see the full trail.
    if n.created_by_id and n.created_by_id != user.id:
        raise HTTPException(status_code=403, detail="error.beneficiaries.note_not_author")
    n.delete()
    return True


async def delete_note(charity, user, beneficiary_id, note_id):
    return await sync_to_async(_delete_note_sync)(charity, user, beneficiary_id, note_id)


# ── Counts ──


def _counts_sync(charity_id) -> dict:
    hq = BeneficiaryHousehold.objects.filter(charity_id=charity_id)
    bq = visible(Beneficiary.objects.filter(charity_id=charity_id))  # the same people the list shows
    by_comm = {}
    for row in bq.exclude(community="").values("community").annotate(n=Count("id")):
        by_comm[row["community"]] = row["n"]
    by_vuln = {}
    for row in bq.exclude(vulnerability="none").values("vulnerability").annotate(n=Count("id")):
        by_vuln[row["vulnerability"]] = row["n"]
    return {"households": hq.count(), "individuals": bq.count(), "by_community": by_comm, "by_vulnerability": by_vuln}


async def counts(charity_id):
    return await sync_to_async(_counts_sync)(charity_id)


# ── Aid report ──


def _reach_report_sync(charity_id) -> dict:
    # The same records the distributions list shows.
    dq = visible(Distribution.objects.filter(charity_id=charity_id), prefix="beneficiary__")
    total = dq.count()
    unique_individuals = dq.exclude(beneficiary_id=None).values("beneficiary_id").distinct().count()
    unique_households = dq.exclude(household_id=None).values("household_id").distinct().count()
    total_value = float(dq.aggregate(s=Sum("value"))["s"] or 0)
    # Money is never summed across currencies: one total per currency ("" = recorded without one).
    value_by_currency = [
        {"currency_code": r["currency__code"] or "", "total": float(r["v"])}
        for r in dq.exclude(value=None).values("currency__code").annotate(v=Sum("value")).order_by("currency__code")
    ]
    by_aid = [
        {"aid_type": r["aid_type"], "count": r["n"], "value": float(r["v"] or 0)}
        for r in dq.values("aid_type").annotate(n=Count("id"), v=Sum("value")).order_by("-n")
    ]
    base = _counts_sync(charity_id)
    return {
        "total_distributions": total,
        "unique_individuals_reached": unique_individuals,
        "unique_households_reached": unique_households,
        "total_value": total_value,
        "value_by_currency": value_by_currency,
        "by_aid_type": by_aid,
        "individuals": base["individuals"],
        "households": base["households"],
        "by_community": base["by_community"],
        "by_vulnerability": base["by_vulnerability"],
    }


async def reach_report(charity_id):
    return await sync_to_async(_reach_report_sync)(charity_id)


# ── Import ──

IMPORT_FIELDS = [
    "first_name",
    "last_name",
    "gender",
    "date_of_birth",
    "community",
    "national_id_number",
    "phone",
    "vulnerability",
    "relation",
    "household_code",
    "household_head",
]


def parse_import_file(content: bytes, filename: str) -> tuple[list[dict], list[str]]:
    """Parse a CSV/XLSX file into normalised row dicts. Returns (rows, the columns that matched a field). The shared
    reader also handles ;-separated / Turkish-encoded CSVs and turns Excel dates into ISO text."""
    from api.table_import.reader import read_cells

    raw_rows = read_cells(content, filename)
    if not raw_rows:
        return [], []
    header = raw_rows[0]
    col_fields = [HEADER_MAP.get(h.strip().lower(), None) for h in header]
    rows = []
    for r in raw_rows[1:]:
        if not any((c or "").strip() for c in r):
            continue
        row = {f: "" for f in IMPORT_FIELDS}
        for idx, field in enumerate(col_fields):
            if field and idx < len(r):
                row[field] = r[idx]
        rows.append(row)
    return rows, [column for column, field in zip(header, col_fields) if field]


def _parse_date(s: str):
    s = (s or "").strip()
    if not s:
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return False  # sentinel: provided but unparseable


def _validate_rows_sync(charity_id, rows: list[dict]) -> dict:
    # Only people this request may see: a mark on a hidden child's ID number would confirm the child. The row is then
    # imported like any other, and whoever may see the child finds the pair (`possible_duplicate_ids`).
    existing_ids = set(
        visible(Beneficiary.objects.filter(charity_id=charity_id))
        .exclude(national_id_number="")
        .values_list("national_id_number", flat=True)
    )
    seen_ids = set()
    out_rows = []
    valid_n = err_n = dup_n = 0
    for i, row in enumerate(rows):
        errors = []
        if not (row.get("first_name") or "").strip():
            errors.append("first_name_required")
        g = (row.get("gender") or "").strip().lower()
        if g and g not in GENDERS:
            errors.append("gender_invalid")
        v = (row.get("vulnerability") or "").strip().lower()
        if v and v not in VULNS:
            errors.append("vulnerability_invalid")
        if _parse_date(row.get("date_of_birth")) is False:
            errors.append("date_invalid")
        nid = (row.get("national_id_number") or "").strip()
        duplicate = bool(nid) and (nid in existing_ids or nid in seen_ids)
        if nid:
            seen_ids.add(nid)
        valid = not errors
        valid_n += 1 if valid else 0
        err_n += 0 if valid else 1
        dup_n += 1 if duplicate else 0
        out_rows.append({"row": i + 1, "data": row, "valid": valid, "errors": errors, "duplicate": duplicate})
    return {
        "total": len(rows),
        "valid_count": valid_n,
        "error_count": err_n,
        "duplicate_count": dup_n,
        "rows": out_rows,
    }


async def validate_rows(charity_id, rows):
    return await sync_to_async(_validate_rows_sync)(charity_id, rows)


def _commit_import_sync(charity, user, rows: list[dict]) -> dict:
    households_created = 0
    created: list[Beneficiary] = []
    with transaction.atomic():
        household_by_code: dict[str, BeneficiaryHousehold] = {}
        for row in rows:
            fn = (row.get("first_name") or "").strip()
            if not fn:
                continue
            g = (row.get("gender") or "").strip().lower()
            v = (row.get("vulnerability") or "").strip().lower()
            dob = _parse_date(row.get("date_of_birth"))
            hh = None
            hcode = (row.get("household_code") or "").strip()
            if hcode:
                hh = household_by_code.get(hcode)
                if hh is None:
                    hh = BeneficiaryHousehold.objects.create(
                        charity=charity,
                        created_by=user,
                        code=_gen_code(charity.id, BeneficiaryHousehold, "H"),
                        head_name=fn + (" " + (row.get("last_name") or "").strip() if row.get("last_name") else ""),
                        community=(row.get("community") or "").strip(),
                        phone=(row.get("phone") or "").strip(),
                    )
                    household_by_code[hcode] = hh
                    households_created += 1
            is_head = (row.get("household_head") or "").strip().lower() in {
                "yes",
                "true",
                "1",
                "evet",
                "x",
                "head",
                "reis",
            }
            person = Beneficiary.objects.create(
                charity=charity,
                created_by=user,
                household=hh,
                code=_gen_code(charity.id, Beneficiary, "B"),
                first_name=fn,
                last_name=(row.get("last_name") or "").strip(),
                date_of_birth=dob if dob else None,
                gender=g if g in GENDERS else "",
                community=(row.get("community") or "").strip(),
                national_id_number=(row.get("national_id_number") or "").strip(),
                phone=(row.get("phone") or "").strip(),
                vulnerability=v if v in VULNS else "none",
                relation=(row.get("relation") or "").strip(),
                is_head=is_head,
            )
            created.append(person)
        report_second_records(charity, created, user=user)
    return {"households_created": households_created, "beneficiaries_created": len(created)}


async def commit_import(charity, user, rows):
    return await sync_to_async(_commit_import_sync)(charity, user, rows)


# ── Export ──

EXPORT_HEADER = [
    "code",
    "first_name",
    "last_name",
    "gender",
    "date_of_birth",
    "age",
    "community",
    "national_id_number",
    "phone",
    "vulnerability",
    "relation",
    "household_code",
    "status",
]


def _export_rows(charity_id, sees_sensitive: bool):
    """One row per person. Without `beneficiaries.view_sensitive` the columns of the sensitive fields stay empty, as
    on the person's record."""
    people = visible(Beneficiary.objects.filter(charity_id=charity_id)).select_related("household")
    hidden = () if sees_sensitive else [EXPORT_HEADER.index(f) for f in BENEFICIARY_FIELDS if f in EXPORT_HEADER]
    for b in people:
        row = [
            b.code,
            b.first_name,
            b.last_name,
            b.gender,
            str(b.date_of_birth or ""),
            _age(b.date_of_birth) or "",
            b.community,
            b.national_id_number,
            b.phone,
            b.vulnerability,
            b.relation,
            b.household.code if b.household_id else "",
            b.status,
        ]
        for index in hidden:
            row[index] = ""
        yield row


def _export_csv_sync(charity_id, sees_sensitive: bool) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(safe_row(EXPORT_HEADER))
    for row in _export_rows(charity_id, sees_sensitive):
        w.writerow(safe_row(row))
    return buf.getvalue()


async def export_csv(charity_id, sees_sensitive: bool):
    return await sync_to_async(_export_csv_sync)(charity_id, sees_sensitive)


def _export_xlsx_sync(charity_id, sees_sensitive: bool) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Beneficiaries"
    ws.append(EXPORT_HEADER)
    for row in _export_rows(charity_id, sees_sensitive):
        ws.append(row)
    out = io.BytesIO()
    save_workbook(wb, out)
    return out.getvalue()


async def export_xlsx(charity_id, sees_sensitive: bool):
    return await sync_to_async(_export_xlsx_sync)(charity_id, sees_sensitive)


# ── Distributions (aid records + signature) ──

_DIST_RELATED = ("beneficiary", "household", "distributed_by__user", "currency")


def serialize_distribution(d: Distribution) -> dict:
    from api.beneficiaries.signatures import signature_url

    return {
        "id": d.id,
        "beneficiary_id": d.beneficiary_id,
        "beneficiary_name": d.beneficiary.full_name if (d.beneficiary_id and d.beneficiary) else "",
        "household_id": d.household_id,
        "household_code": d.household.code if (d.household_id and d.household) else "",
        "aid_type": d.aid_type,
        "description": d.description,
        "quantity": float(d.quantity or 0),
        "unit": d.unit,
        "value": float(d.value) if d.value is not None else None,
        "currency_code": d.currency.code if (d.currency_id and d.currency) else "",
        "distributed_at": d.distributed_at,
        "distributed_by_id": d.distributed_by_id,
        "distributed_by_name": (
            d.distributed_by.user.full_name
            if (d.distributed_by_id and d.distributed_by and d.distributed_by.user)
            else ""
        ),
        "id_verified": d.id_verified,
        "signature_url": signature_url(d),
        "signed_at": d.signed_at,
        "status": d.status,
        "notes": d.notes,
        "created_at": d.created_at,
    }


def _resolve_currency(data: dict, charity) -> None:
    from api.currencies.services import charity_scope
    from apps.currencies.models import Currency

    if "currency_code" not in data:
        return
    code = data.pop("currency_code")
    data["currency"] = Currency.objects.filter(charity_scope(charity), code=code.upper()).first() if code else None


def _list_distributions_sync(charity_id, filters) -> dict:
    # Aid records of a child with an orphan file stay out like the child (apps/orphans/shield.py); household-only
    # records stay.
    qs = visible(Distribution.objects.filter(charity_id=charity_id), prefix="beneficiary__").select_related(
        *_DIST_RELATED
    )
    for f in ("beneficiary_id", "household_id", "aid_type", "status"):
        if filters.get(f):
            qs = qs.filter(**{f: filters[f]})
    count = qs.count()
    offset, limit = filters.get("offset", 0), filters.get("limit", 100)
    return {"count": count, "results": [serialize_distribution(d) for d in qs[offset : offset + limit]]}


async def list_distributions(charity_id, filters):
    return await sync_to_async(_list_distributions_sync)(charity_id, filters)


def _create_distribution_sync(charity, user, data: dict) -> dict:
    _require_charity_records(charity, data)
    _resolve_currency(data, charity)
    d = Distribution.objects.create(charity=charity, created_by=user, **data)
    d = Distribution.objects.select_related(*_DIST_RELATED).get(id=d.id)
    return serialize_distribution(d)


async def create_distribution(charity, user, data):
    return await sync_to_async(_create_distribution_sync)(charity, user, data)


def _update_distribution_sync(charity, dist_id, data: dict):
    d = visible(Distribution.objects.filter(id=dist_id, charity=charity), prefix="beneficiary__").first()
    if not d:
        return None
    _require_charity_records(charity, data)
    _resolve_currency(data, charity)
    if "currency" in data:
        d.currency = data.pop("currency")
    for k, v in data.items():
        setattr(d, k, v)
    d.save()
    d = Distribution.objects.select_related(*_DIST_RELATED).get(id=d.id)
    return serialize_distribution(d)


async def update_distribution(charity, dist_id, data):
    return await sync_to_async(_update_distribution_sync)(charity, dist_id, data)


def _delete_distribution_sync(charity, dist_id) -> bool:
    d = visible(Distribution.objects.filter(id=dist_id, charity=charity), prefix="beneficiary__").first()
    if d is None:
        return False
    d.delete()
    return True


async def delete_distribution(charity, dist_id) -> bool:
    return await sync_to_async(_delete_distribution_sync)(charity, dist_id)


def _set_signature_sync(charity, dist_id, filename: str, content: bytes):
    from django.core.files.base import ContentFile
    from django.utils import timezone

    from apps.files.stored_files import delete_later

    d = visible(Distribution.objects.filter(id=dist_id, charity=charity), prefix="beneficiary__").first()
    if not d:
        return None
    replaced = d.signature.name
    d.signature.save(filename, ContentFile(content), save=False)
    d.signed_at = timezone.now()
    d.save()
    delete_later(d.signature.storage, replaced)
    d = Distribution.objects.select_related(*_DIST_RELATED).get(id=d.id)
    return serialize_distribution(d)


async def set_signature(charity, dist_id, filename, content):
    return await sync_to_async(_set_signature_sync)(charity, dist_id, filename, content)


# ── Feedback / CFM ──

_FB_RELATED = ("beneficiary", "household", "assigned_to__user")


def serialize_feedback(f: BeneficiaryFeedback) -> dict:
    return {
        "id": f.id,
        "beneficiary_id": f.beneficiary_id,
        "beneficiary_name": (
            f.beneficiary.full_name if (f.beneficiary_id and f.beneficiary) else (f.contact_name or "")
        ),
        "household_id": f.household_id,
        "household_code": f.household.code if (f.household_id and f.household) else "",
        "type": f.type,
        "channel": f.channel,
        "category": f.category,
        "subject": f.subject,
        "message": f.message,
        "is_sensitive": f.is_sensitive,
        "status": f.status,
        "assigned_to_id": f.assigned_to_id,
        "assigned_to_name": (
            f.assigned_to.user.full_name if (f.assigned_to_id and f.assigned_to and f.assigned_to.user) else ""
        ),
        "resolution": f.resolution,
        "resolved_at": f.resolved_at,
        "satisfaction": f.satisfaction,
        "contact_name": f.contact_name,
        "contact_phone": f.contact_phone,
        "source": f.source,
        "created_at": f.created_at,
    }


def _list_feedback_sync(charity_id, filters, handles_feedback: bool) -> dict:
    qs = visible(BeneficiaryFeedback.objects.filter(charity_id=charity_id), prefix="beneficiary__").select_related(
        *_FB_RELATED
    )
    for f in ("type", "status", "beneficiary_id"):
        if filters.get(f):
            qs = qs.filter(**{f: filters[f]})
    if filters.get("beneficiary_id") and not handles_feedback:
        qs = qs.filter(is_sensitive=False)  # a hit would say whom the sensitive complaint is about
    count = qs.count()
    offset, limit = filters.get("offset", 0), filters.get("limit", 100)
    return {"count": count, "results": [serialize_feedback(x) for x in qs[offset : offset + limit]]}


async def list_feedback(charity_id, filters, handles_feedback: bool):
    return await sync_to_async(_list_feedback_sync)(charity_id, filters, handles_feedback)


def _create_feedback_sync(charity, user, data: dict) -> dict:
    from django.utils import timezone

    _require_charity_records(charity, data)
    if data.get("status") == "resolved":
        data["resolved_at"] = timezone.now()
    f = BeneficiaryFeedback.objects.create(charity=charity, created_by=user, **data)
    f = BeneficiaryFeedback.objects.select_related(*_FB_RELATED).get(id=f.id)
    return serialize_feedback(f)


async def create_feedback(charity, user, data):
    return await sync_to_async(_create_feedback_sync)(charity, user, data)


def _feedback_to_change(charity, fb_id, handles_feedback: bool) -> BeneficiaryFeedback | None:
    """The complaint, locked. Someone who cannot read a sensitive one may not touch it: taking the mark off would open
    it, any other change would overwrite what is hidden, and nothing brings a deleted text back."""
    f = (
        visible(BeneficiaryFeedback.objects.filter(id=fb_id, charity=charity), prefix="beneficiary__")
        .select_for_update(of=("self",))
        .first()
    )
    if f is not None and f.is_sensitive and not handles_feedback:
        raise HTTPException(status_code=403, detail=SENSITIVE_WRITE_FORBIDDEN)
    return f


@transaction.atomic
def _update_feedback_sync(charity, fb_id, data: dict, handles_feedback: bool):
    from django.utils import timezone

    f = _feedback_to_change(charity, fb_id, handles_feedback)
    if not f:
        return None
    _require_charity_records(charity, data)
    for k, v in data.items():
        setattr(f, k, v)
    if f.status == "resolved" and not f.resolved_at:
        f.resolved_at = timezone.now()
    f.save()
    f = BeneficiaryFeedback.objects.select_related(*_FB_RELATED).get(id=f.id)
    return serialize_feedback(f)


async def update_feedback(charity, fb_id, data, handles_feedback: bool):
    return await sync_to_async(_update_feedback_sync)(charity, fb_id, data, handles_feedback)


@transaction.atomic
def _delete_feedback_sync(charity, fb_id, handles_feedback: bool) -> bool:
    f = _feedback_to_change(charity, fb_id, handles_feedback)
    if f is None:
        return False
    f.delete()
    return True


async def delete_feedback(charity, fb_id, handles_feedback: bool) -> bool:
    return await sync_to_async(_delete_feedback_sync)(charity, fb_id, handles_feedback)


def _feedback_counts_sync(charity_id) -> dict:
    # The same feedback the list shows.
    qs = visible(BeneficiaryFeedback.objects.filter(charity_id=charity_id), prefix="beneficiary__")
    total = qs.count()
    open_n = qs.filter(status__in=["new", "in_review"]).count()
    resolved_n = qs.filter(status__in=["resolved", "closed"]).count()
    avg = qs.exclude(satisfaction__isnull=True).aggregate(a=Avg("satisfaction"))["a"]
    by_type = {row["type"]: row["n"] for row in qs.values("type").annotate(n=Count("id"))}
    return {
        "total": total,
        "open": open_n,
        "resolved": resolved_n,
        "avg_satisfaction": round(avg, 2) if avg is not None else None,
        "by_type": by_type,
    }


async def feedback_counts(charity_id):
    return await sync_to_async(_feedback_counts_sync)(charity_id)


def _public_charity(charity_id):
    """The organization behind the public feedback form, while it is active and has the module on."""
    from apps.modules import gate
    from apps.tenants.models import Charity

    if not gate.module_enabled_sync(charity_id, "beneficiaries"):
        return None
    return Charity.objects.filter(id=charity_id, is_active=True).first()


def _public_feedback_form_sync(charity_id) -> dict | None:
    from api.utils import build_media_url

    charity = _public_charity(charity_id)
    if not charity:
        return None
    return {
        "charity_name": charity.name,
        "charity_logo_url": build_media_url(charity.logo.url) if charity.logo else "",
        "charity_privacy_url": charity.privacy_policy_url,
        "charity_color": charity.primary_color or "",
    }


async def public_feedback_form(charity_id) -> dict | None:
    return await sync_to_async(_public_feedback_form_sync)(charity_id)


def _public_create_feedback_sync(data: dict) -> bool:
    charity = _public_charity(data.pop("charity_id"))
    if not charity:
        return False
    BeneficiaryFeedback.objects.create(charity=charity, source="public", channel="form", status="new", **data)
    return True


async def public_create_feedback(data):
    return await sync_to_async(_public_create_feedback_sync)(data)
