"""Household assessments: rounds and their codes, saving an assessment (office, phone, import) as a new version,
reading them back per viewer, the roster's open decisions, the document number's logged reveal.

Append-only by design: an edit is a new version (`previous` = the row it replaces, `is_latest` moves), so a visit
six months later and a correction both keep what was there before. Codes: the first assessment of a household in
a round takes the round's next number (`HHA-001`); later versions in the same round keep that code.
"""

import logging
from contextlib import contextmanager
from uuid import UUID

from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction
from django.db.models import Count, Max, Q
from fastapi import HTTPException

from api.table_import.values import phone_digits
from apps.assessments.models import AssessmentAccessLog, AssessmentMember, AssessmentRound, HouseholdAssessment
from apps.assessments.sensitive import (
    MEMBER_SENSITIVE_FIELDS,
    SENSITIVE_FIELDS,
    SPECIAL_GROUPS,
    groups_needing_consent,
    mask_document,
)
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans import shield

from . import roster
from .access import Viewer
from .names import person_key, text_key
from .schemas import AssessmentData

logger = logging.getLogger(__name__)
DATA_FIELDS = tuple(AssessmentData.model_fields)
PAGE_SIZE = 50
# A phone number this short is no evidence of the same household.
_MIN_PHONE_DIGITS = 7
_MAX_POSSIBLE_DUPLICATES = 5


# ── rounds ──


def _round_out(r: AssessmentRound, counts: dict | None = None) -> dict:
    counts = counts or {}
    return {
        "id": r.id,
        "name": r.name,
        "code_prefix": r.code_prefix,
        "last_number": r.last_number,
        "country": r.country,
        "region": r.region,
        "starts_on": r.starts_on,
        "ends_on": r.ends_on,
        "status": r.status,
        "description": r.description,
        "targets": r.targets or {},
        "households": counts.get("households", 0),
        "assessments": counts.get("assessments", 0),
        "created_at": r.created_at,
    }


def list_rounds_sync(charity) -> list[dict]:
    rounds = AssessmentRound.objects.filter(charity=charity).annotate(
        n_assessments=Count("assessments"), n_households=Count("assessments__household", distinct=True)
    )
    return [_round_out(r, {"households": r.n_households, "assessments": r.n_assessments}) for r in rounds]


def round_or_404(charity, round_id) -> AssessmentRound:
    found = AssessmentRound.objects.filter(charity=charity, id=round_id).first()
    if found is None:
        raise HTTPException(status_code=404, detail="error.assessments.round_not_found")
    return found


def get_round_sync(charity, round_id) -> dict:
    r = round_or_404(charity, round_id)
    counts = HouseholdAssessment.objects.filter(round=r).aggregate(
        assessments=Count("id"), households=Count("household", distinct=True)
    )
    return _round_out(r, counts)


def create_round_sync(charity, user, data: dict) -> dict:
    if AssessmentRound.objects.filter(charity=charity, code_prefix=data["code_prefix"]).exists():
        raise HTTPException(status_code=409, detail="error.assessments.prefix_taken")
    try:
        with transaction.atomic():
            created = AssessmentRound.objects.create(charity=charity, created_by=user, **data)
    except IntegrityError:
        raise HTTPException(status_code=409, detail="error.assessments.prefix_taken") from None
    return get_round_sync(charity, created.id)


def update_round_sync(charity, round_id, data: dict) -> dict:
    with transaction.atomic():
        # Locked like a save that takes a code, so this full save never writes back an older `last_number`.
        r = AssessmentRound.objects.select_for_update().filter(charity=charity, id=round_id).first()
        if r is None:
            raise HTTPException(status_code=404, detail="error.assessments.round_not_found")
        for key, value in data.items():
            setattr(r, key, value)
        if r.starts_on and r.ends_on and r.ends_on < r.starts_on:
            raise HTTPException(status_code=400, detail="error.assessments.invalid_dates")
        r.save()
    return get_round_sync(charity, r.id)


def delete_round_sync(charity, round_id) -> None:
    r = round_or_404(charity, round_id)
    if HouseholdAssessment.objects.filter(round=r).exists():
        raise HTTPException(status_code=409, detail="error.assessments.round_has_assessments")
    r.delete()


# ── saving ──


def _household_for(charity, user, data: dict) -> tuple[BeneficiaryHousehold, bool, list[str]]:
    """(household, made_now, households a household made now may duplicate). An existing one is locked so two saves
    never take the same version."""
    if data.get("household_id"):
        household = (
            BeneficiaryHousehold.objects.select_for_update().filter(charity=charity, id=data["household_id"]).first()
        )
        if household is None:
            raise HTTPException(status_code=404, detail="error.assessments.household_not_found")
        return household, False, []
    new = data["household"]
    rows = _household_rows(charity)
    same = matching_household(charity, new["head_name"], new.get("phone", ""), household_index(charity, rows))
    if same is not None:
        # The same head of household with the same phone: this is that household, not a new one.
        return BeneficiaryHousehold.objects.select_for_update().get(id=same.id), False, []
    possible = possible_duplicates(rows, new)
    from api.beneficiaries.services import _create_household_sync

    created = _create_household_sync(
        charity,
        user,
        {
            **new,
            "family_size": data.get("total_members"),
            "female_headed": data.get("head_gender") == "female",
        },
    )
    return BeneficiaryHousehold.objects.select_for_update().get(id=created["id"]), True, possible


def _household_key(head_name: str, phone: str) -> tuple[str, str] | None:
    digits = phone_digits(phone)[-10:]
    name = person_key(head_name)
    return (name, digits) if digits and name else None


def _household_rows(charity) -> list[tuple]:
    """(id, head name, phone, community) of the organization's households: one query for a save's matching."""
    return list(
        BeneficiaryHousehold.objects.filter(charity=charity).values_list("id", "head_name", "phone", "community")
    )


def household_index(charity, rows: list[tuple] | None = None) -> dict:
    """(head name key, last ten phone digits) → household id, for every household with a phone."""
    index = {}
    for household_id, head_name, phone, _community in rows if rows is not None else _household_rows(charity):
        key = _household_key(head_name, phone)
        if key is not None:
            index.setdefault(key, household_id)
    return index


def possible_duplicates(rows: list[tuple], new: dict) -> list[str]:
    """Households a new household may be although head and phone did not both match: the same phone number, or the
    same head of household (name key) in the same community (or either names none). Ids, at most five. A phone
    visit offline can only make a new household, so this is how a second visit spelled another way is not silent."""
    digits = phone_digits(new.get("phone", ""))[-10:]
    digits = digits if len(digits) >= _MIN_PHONE_DIGITS else ""
    head = person_key(new.get("head_name", ""))
    community = text_key(new.get("community", ""))
    found = []
    for household_id, head_name, phone, other_community in rows:
        same_phone = bool(digits) and phone_digits(phone)[-10:] == digits
        other = text_key(other_community)
        same_head = bool(head) and person_key(head_name) == head and (not community or not other or community == other)
        if same_phone or same_head:
            found.append(str(household_id))
    return found[:_MAX_POSSIBLE_DUPLICATES]


def matching_household(charity, head_name: str, phone: str, index: dict | None = None) -> BeneficiaryHousehold | None:
    """A household with the same head of household (name key) and the same phone number, or None."""
    key = _household_key(head_name, phone)
    if key is None:
        return None
    found = (index if index is not None else household_index(charity)).get(key)
    return BeneficiaryHousehold.objects.filter(id=found).first() if found else None


def _code_in_round(round_: AssessmentRound, household) -> tuple[str, int]:
    earlier = (
        HouseholdAssessment.objects.filter(round=round_, household=household)
        .order_by("-version")
        .values("code", "number")
        .first()
    )
    if earlier:
        return earlier["code"], earlier["number"]
    # Above both the counter and every number in use: a counter moved back (an old undo, a stale save) never hands
    # out a code twice. The round row is locked by the caller.
    top = HouseholdAssessment.objects.filter(round=round_).aggregate(top=Max("number"))["top"] or 0
    round_.last_number = max(round_.last_number, top) + 1
    round_.save(update_fields=["last_number", "updated_at"])
    return f"{round_.code_prefix}-{round_.last_number:03d}", round_.last_number


def check_may_version(viewer: Viewer, based_on_id) -> None:
    """A new version from a saved one (`based_on_id`) needs every level of it in view (sensitive and each special
    group): a version saved by someone who sees only blanks would become the newest with those values gone (the
    screen's `canMakeNewVersion`). A phone visit without `based_on_id` is a fresh assessment and passes."""
    if based_on_id and not viewer.sees_all:
        raise HTTPException(status_code=403, detail="error.assessments.version_blocked")


def check_consent(data: dict, source: str) -> None:
    """Identity and health values are kept only with recorded consent: the office form and the phone are
    refused (422). The protection concern is not: it is kept without consent. A table import keeps
    the row and its values; the row is consent-less, so the `consent_missing` list shows it, and
    the import warns."""
    if source != "import" and not data.get("consent_given") and groups_needing_consent(data):
        raise HTTPException(status_code=422, detail="error.assessments.special_needs_consent")


def save_assessment_sync(
    charity,
    user,
    data: dict,
    *,
    source: str,
    client_uuid: UUID | None = None,
    signature: dict | None = None,
    check_stale: bool = True,
    on_created=None,
) -> HouseholdAssessment:
    """One new assessment version with its roster, in one transaction. `on_created(kind, id)` is told of every
    household, person and assessment made (the table import keeps them for its rollback)."""
    check_consent(data, source)
    with _files_removed_on_failure() as written, transaction.atomic():
        round_ = AssessmentRound.objects.select_for_update().filter(charity=charity, id=data["round_id"]).first()
        if round_ is None:
            raise HTTPException(status_code=404, detail="error.assessments.round_not_found")
        if round_.status == "closed" and source != "import":
            raise HTTPException(status_code=409, detail="error.assessments.round_closed")
        household, made, possible = _household_for(charity, user, data)
        if made and on_created:
            on_created("household", household.id)
        latest = HouseholdAssessment.objects.filter(household=household, is_latest=True).first()
        based_on = data.get("based_on_id")
        if check_stale and based_on and (latest is None or latest.id != based_on):
            raise HTTPException(status_code=409, detail="error.assessments.stale_version")
        code, number = _code_in_round(round_, household)
        version = (HouseholdAssessment.objects.filter(household=household).aggregate(v=Max("version"))["v"] or 0) + 1
        if latest is not None:
            latest.is_latest = False
            latest.save(update_fields=["is_latest"])
        assessment = HouseholdAssessment(
            charity=charity,
            household=household,
            round=round_,
            code=code,
            number=number,
            version=version,
            previous=latest,
            is_latest=True,
            source=source,
            client_uuid=client_uuid,
            legacy_code=data.get("legacy_code", ""),
            possible_duplicate_ids=possible,
            collector=user if source != "import" else None,
            created_by=user,
            **{name: data[name] for name in DATA_FIELDS if name in data},
        )
        if not assessment.collector_name and source != "import" and user is not None:
            assessment.collector_name = (user.full_name or user.email)[:200]
        assessment.save()
        if on_created:
            on_created("assessment", assessment.id)
        sees_children = shield.sees_orphan_children(user, charity)
        matcher = roster.Matcher(household, data.get("members") or [], sees_children=sees_children, based_on=based_on)
        _save_roster(charity, user, assessment, matcher, on_created)
        if signature:
            written.append(_store_signature(assessment, signature))
    return assessment


@contextmanager
def _files_removed_on_failure():
    """Files a save wrote are removed again when the save fails, its commit included (a row deleted later takes its
    file with it after commit: apps/files/stored_files.py)."""
    written: list[tuple] = []
    try:
        yield written
    except BaseException:
        for storage, name in written:
            try:
                storage.delete(name)
            except Exception:
                logger.exception("assessment signature file %s could not be removed", name)
        raise


def _store_signature(assessment: HouseholdAssessment, signature: dict) -> tuple:
    """The drawn consent signature, written last (once the roster passed, so a refused save leaves no file); the row
    gets its name by update() (a sensitive field the history never keeps anyway)."""
    stored = assessment.consent_signature
    stored.save(signature["filename"], ContentFile(signature["content"]), save=False)
    HouseholdAssessment.objects.filter(pk=assessment.pk).update(consent_signature=stored.name)
    return stored.storage, stored.name


def _save_roster(charity, user, assessment, matcher: roster.Matcher, on_created) -> None:
    for position, row in enumerate(matcher.rows):
        found = matcher.match(position)
        status, beneficiary = found.status, found.person
        if status == roster.CREATE:
            beneficiary = roster.beneficiary_from_row(charity, user, matcher.household, row)
            status = AssessmentMember.Match.CREATED
            matcher.remember(beneficiary, row)
            if on_created:
                on_created("beneficiary", beneficiary.id)
        AssessmentMember.objects.create(
            assessment=assessment,
            beneficiary=beneficiary,
            position=position,
            given_name=row["given_name"],
            family_name=row.get("family_name", ""),
            birth_year=row.get("birth_year"),
            gender=row.get("gender", ""),
            relation=row.get("relation", ""),
            school_work=row.get("school_work", ""),
            needs=row.get("needs") or [],
            vocational_field=row.get("vocational_field", ""),
            match_status=status,
            candidate_ids=found.candidates,
            former_id=found.former_id,
        )


def resolve_member_sync(charity, user, assessment_id, member_id, action: str, beneficiary_id=None) -> dict:
    """The decision on a row under review. Someone who may see orphan children also decides on a row that was saved by
    someone who may not and fits such a child: "link" puts the child on the row (the member made in the child's place
    stays in the register until it is removed there), "create" says they are two people. Someone who may not decides only
    on rows they see under review (`roster.under_review`); every other row gets one and the same 409, and what they
    decide keeps the child's id on the row."""
    sees_children = shield.sees_orphan_children(user, charity)
    with transaction.atomic():
        member = (
            AssessmentMember.objects.select_for_update()
            .filter(id=member_id, assessment_id=assessment_id, assessment__charity=charity)
            .select_related("assessment__household")
            .first()
        )
        if member is None:
            raise HTTPException(status_code=404, detail="error.assessments.member_not_found")
        if not member.assessment.is_latest:
            # The newer version carries the roster on; a decision here would be lost or made twice.
            raise HTTPException(status_code=409, detail="error.assessments.stale_version")
        ids = [str(value) for value in (member.beneficiary_id, *(member.candidate_ids or [])) if value]
        hidden = roster.hidden_children([beneficiary_id, *ids], sees_children)
        in_review = roster.under_review(member, roster.shows_links(charity, sees_children), hidden)
        if not in_review and not (sees_children and member.candidate_ids):
            raise HTTPException(status_code=409, detail="error.assessments.member_not_in_review")
        household = member.assessment.household
        if action == "link":
            target = Beneficiary.objects.filter(charity=charity, household=household, id=beneficiary_id).first()
            if target is None or str(target.id) in hidden:
                raise HTTPException(status_code=400, detail="error.assessments.member_not_in_household")
            member.beneficiary = target
            member.match_status = AssessmentMember.Match.LINKED
        elif in_review:
            row = {
                "given_name": member.given_name,
                "family_name": member.family_name,
                "gender": member.gender,
                "relation": member.relation,
            }
            member.beneficiary = roster.beneficiary_from_row(charity, user, household, row)
            member.match_status = AssessmentMember.Match.CREATED
        # What this person may not see stays on the row for those who may.
        member.candidate_ids = [value for value in dict.fromkeys(ids) if value in hidden]
        member.former_id = None
        member.save(update_fields=["beneficiary", "match_status", "candidate_ids", "former_id"])
    return {"id": member.id, "beneficiary_id": member.beneficiary_id, "match_status": member.match_status}


def existing_by_client_uuid(charity, client_uuid) -> HouseholdAssessment | None:
    return HouseholdAssessment.objects.filter(charity=charity, client_uuid=client_uuid).first()


def delete_assessment_sync(charity, assessment_id, *, sees_children: bool = False) -> None:
    """`sees_children`: the person may see orphan children (`apps.orphans.shield.sees_orphan_children`); only then is
    a refusal because of an orphan visit named as such."""
    from apps.orphans.visits import assessment_has_done_visit

    with transaction.atomic():
        found = HouseholdAssessment.objects.filter(charity=charity, id=assessment_id).values("household_id").first()
        if found is None:
            raise HTTPException(status_code=404, detail="error.assessments.not_found")
        # The household first, as a save does (round → household → versions): a save running at the same time waits
        # instead of moving `is_latest` under this delete.
        BeneficiaryHousehold.objects.select_for_update().filter(id=found["household_id"]).first()
        assessment = HouseholdAssessment.objects.select_for_update().filter(charity=charity, id=assessment_id).first()
        if assessment is None:
            raise HTTPException(status_code=404, detail="error.assessments.not_found")
        if assessment_has_done_visit(assessment.id):
            # A done reassessment visit of an orphan file is this version: correct it with a new version instead. "An
            # orphan file's visit" is orphan-module data, so others get a neutral "in use".
            code = shield.in_use_code(sees_children, "error.assessments.version_in_use", shield.ASSESSMENT_HAS_VISIT)
            raise HTTPException(status_code=409, detail=code)
        was_latest = assessment.is_latest
        household_id = assessment.household_id
        HouseholdAssessment.objects.filter(previous=assessment).update(previous=assessment.previous_id)
        # The signature file goes with the row once the delete commits (apps/files/stored_files.py).
        assessment.delete()
        if was_latest:
            newest = HouseholdAssessment.objects.filter(household_id=household_id).order_by("-version").first()
            if newest is not None:
                newest.is_latest = True
                newest.save(update_fields=["is_latest"])


# ── reading ──


def _blank(value):
    if isinstance(value, list):
        return []
    if isinstance(value, bool):
        return False
    if isinstance(value, str):
        return ""
    return None


def _waits(m: AssessmentMember, viewer: Viewer, hidden: set[str]) -> bool:
    """A decision waits on the row: it is under review or, for someone who may see orphan children, it was saved by
    someone who may not and fits such a child."""
    return bool(viewer.children and m.candidate_ids) or roster.under_review(m, viewer.links, hidden)


def waiting_count(assessment: HouseholdAssessment, viewer: Viewer) -> int:
    members = list(assessment.members.all())
    hidden = roster.hidden_children([c for m in members for c in m.candidate_ids or []], viewer.children)
    return sum(1 for m in members if _waits(m, viewer, hidden))


def _waiting_rows(charity, viewer: Viewer) -> Count:
    """`_waits`, counted per assessment in the database."""
    waits = Q(members__match_status__in=roster.WAITING)
    if viewer.children:
        waits |= Q(members__candidate_ids__0__isnull=False)
    elif not viewer.links:
        # Open decisions are few, and their candidates are a JSON list: read here, for every database alike.
        rows = list(
            AssessmentMember.objects.filter(
                assessment__charity=charity, match_status=AssessmentMember.Match.REVIEW, candidate_ids__0__isnull=False
            ).only("match_status", "candidate_ids")
        )
        hidden = roster.hidden_children([c for m in rows for c in m.candidate_ids], viewer.children)
        shown = [m.id for m in rows if roster.under_review(m, viewer.links, hidden)]
        waits = Q(members__match_status=AssessmentMember.Match.UNCLEAR) | Q(members__in=shown)
    return Count("members", filter=waits)


def _member_out(m: AssessmentMember, viewer: Viewer, candidates: dict, hidden: set[str]) -> dict:
    # `candidates` holds the people still in the household.
    shown = [c for c in roster.shown_candidates(m, viewer.links, hidden, viewer.children) if c in candidates]
    beneficiary_id, match_status = roster.shown_link(m, viewer.links, hidden)
    out = {
        "id": m.id,
        "position": m.position,
        "beneficiary_id": beneficiary_id,
        "match_status": match_status,
        "candidate_ids": shown,
        "candidates": [candidates[c] for c in shown],
        "needs": m.needs or [],
        **{name: getattr(m, name) for name in MEMBER_SENSITIVE_FIELDS},
    }
    if not viewer.sensitive:
        out.update({name: _blank(getattr(m, name)) for name in MEMBER_SENSITIVE_FIELDS})
        out["candidate_ids"] = []
        out["candidates"] = []
    return out


def _review_candidates(assessment: HouseholdAssessment, members: list[AssessmentMember], viewer: Viewer) -> dict:
    """{id: {id, given_name, family_name, birth_year}} of the people rows under review may be, for a reader of the
    roster's names (`assessments.view_sensitive`): the decision buttons name them without `beneficiaries.view`.
    Only this household's members in this organization; one query for the whole roster."""
    if not viewer.sensitive:
        return {}
    wanted = {
        c for m in members if viewer.children or m.match_status in roster.WAITING for c in (m.candidate_ids or [])
    }
    if not wanted:
        return {}
    found = Beneficiary.objects.filter(
        charity_id=assessment.charity_id, household_id=assessment.household_id, id__in=wanted
    ).only("id", "first_name", "last_name", "date_of_birth")
    if not viewer.children:
        # A child with an orphan file is named only to a person who may see orphan children.
        found = shield.without_children(found)
    people = list(found)
    years = roster._birth_years(people)
    return {
        str(b.id): {
            "id": str(b.id),
            "given_name": b.first_name,
            "family_name": b.last_name,
            "birth_year": years.get(b.id),
        }
        for b in people
    }


def _household_out(household: BeneficiaryHousehold, viewer: Viewer) -> dict:
    sees_head = viewer.sensitive or viewer.beneficiaries_view
    return {
        "id": household.id,
        "code": household.code,
        "head_name": household.head_name if sees_head else "",
        "community": household.community,
        "city": household.city,
        "district": household.district,
    }


def serialize(assessment: HouseholdAssessment, viewer: Viewer, *, detail: bool = True) -> dict:
    from .signatures import signature_url

    out = {
        "id": assessment.id,
        "code": assessment.code,
        "version": assessment.version,
        "is_latest": assessment.is_latest,
        "previous_id": assessment.previous_id,
        "source": assessment.source,
        "legacy_code": assessment.legacy_code,
        "round": {
            "id": assessment.round_id,
            "name": assessment.round.name,
            "code_prefix": assessment.round.code_prefix,
        },
        "household": _household_out(assessment.household, viewer),
        "collector_id": assessment.collector_id,
        "created_at": assessment.created_at,
        **{name: getattr(assessment, name) for name in DATA_FIELDS},
        "consent_signature_url": signature_url(assessment),
        "hidden": [],
    }
    out["document_number"] = mask_document(assessment.document_number)
    if not viewer.sensitive:
        out.update({name: _blank(out.get(name)) for name in SENSITIVE_FIELDS if name != "consent_signature"})
        out["consent_signature_url"] = ""
        out["hidden"].append("sensitive")
    for group, fields in SPECIAL_GROUPS.items():
        if not viewer.sees(group):
            out.update({name: _blank(out.get(name)) for name in fields})
            out["hidden"].append(group)
    if detail:
        members = list(assessment.members.all())
        candidates = _review_candidates(assessment, members, viewer)
        named = [value for m in members for value in (m.beneficiary_id, *(m.candidate_ids or []))]
        hidden = roster.hidden_children(named, viewer.children)
        out["links_hidden"] = not viewer.links
        out["members"] = [_member_out(m, viewer, candidates, hidden) for m in members]
        out["review_count"] = sum(1 for m in members if _waits(m, viewer, hidden))
        out["possible_duplicates"] = _possible_duplicates_out(assessment)
    return out


def _possible_duplicates_out(assessment: HouseholdAssessment) -> list[dict]:
    """The registered households this version's new household may be, still in this organization: ids and codes only
    (level A); no query when there are none."""
    if not assessment.possible_duplicate_ids:
        return []
    return list(
        BeneficiaryHousehold.objects.filter(charity_id=assessment.charity_id, id__in=assessment.possible_duplicate_ids)
        .order_by("code")
        .values("id", "code")
    )


def _detail_queryset(charity):
    return (
        HouseholdAssessment.objects.filter(charity=charity)
        .select_related("round", "household")
        .prefetch_related("members")
    )


def log_access(
    charity, viewer: Viewer, action: str, *, assessment=None, groups=(), row_count: int = 0, reason: str = ""
) -> None:
    """One content-free `AssessmentAccessLog` row; a row about one version also keeps its household id and code, so
    it still names the record after the version is deleted."""
    AssessmentAccessLog.objects.create(
        charity=charity,
        user=viewer.user,
        action=action,
        assessment=assessment,
        household_id=assessment.household_id if assessment is not None else None,
        code=assessment.code if assessment is not None else "",
        groups=list(groups),
        row_count=row_count,
        reason=reason[:500],
    )


def get_assessment_sync(charity, viewer: Viewer, assessment_id, *, log: bool = True) -> dict:
    """The detail. Opening it writes the access log with the special groups shown (`log=False` for the answer to the
    viewer's own save: nothing was opened)."""
    assessment = _detail_queryset(charity).filter(id=assessment_id).first()
    if assessment is None:
        raise HTTPException(status_code=404, detail="error.assessments.not_found")
    opened = [group for group in SPECIAL_GROUPS if viewer.sees(group)]
    if log and opened:
        log_access(charity, viewer, AssessmentAccessLog.Action.VIEW_SPECIAL, assessment=assessment, groups=opened)
    out = serialize(assessment, viewer)
    out["versions"] = [
        {
            "id": row["id"],
            "version": row["version"],
            "code": row["code"],
            "visit_date": row["visit_date"],
            "created_at": row["created_at"],
            "is_latest": row["is_latest"],
            "source": row["source"],
        }
        for row in HouseholdAssessment.objects.filter(household_id=assessment.household_id)
        .order_by("-version")
        .values("id", "version", "code", "visit_date", "created_at", "is_latest", "source")
    ]
    return out


def reveal_document_sync(charity, viewer: Viewer, assessment_id, reason: str) -> dict:
    assessment = HouseholdAssessment.objects.filter(charity=charity, id=assessment_id).first()
    if assessment is None:
        raise HTTPException(status_code=404, detail="error.assessments.not_found")
    log_access(
        charity, viewer, AssessmentAccessLog.Action.REVEAL_DOCUMENT, assessment=assessment, groups=["identity"],
        reason=reason,
    )  # fmt: skip
    return {"document_number": assessment.document_number}


def _summary(a: HouseholdAssessment, viewer: Viewer) -> dict:
    return {
        "id": a.id,
        "code": a.code,
        "version": a.version,
        "is_latest": a.is_latest,
        "source": a.source,
        "legacy_code": a.legacy_code,
        "round": {"id": a.round_id, "name": a.round.name, "code_prefix": a.round.code_prefix},
        "household": _household_out(a.household, viewer),
        "visit_date": a.visit_date,
        "country": a.country,
        "city": a.city,
        "region": a.region,
        "consent_given": a.consent_given,
        "interventions": a.interventions or [],
        "total_members": a.total_members,
        "children_under_18": a.children_under_18,
        "head_full_name": a.head_full_name if viewer.sensitive else "",
        "review_count": getattr(a, "n_review", 0),
        # Roster rows typed in, for the list's people column when the household's total was left empty.
        "member_count": getattr(a, "n_members", None),
        "possible_duplicate": bool(a.possible_duplicate_ids),
        "created_at": a.created_at,
    }


def protection_filtered(viewer: Viewer, filters: dict) -> bool:
    """The list is narrowed by the protection flag: a special-category read of every row it returns (logged)."""
    return bool(filters.get("protection_concern")) and viewer.sees("protection")


def filtered_rows(charity, viewer: Viewer, filters: dict) -> list[HouseholdAssessment]:
    qs = (
        HouseholdAssessment.objects.filter(charity=charity)
        .select_related("round", "household")
        .annotate(
            n_review=_waiting_rows(charity, viewer),
            n_members=Count("members"),
        )
    )
    if filters.get("household_id"):
        qs = qs.filter(household_id=filters["household_id"])
    elif filters.get("latest_only", True):
        qs = qs.filter(is_latest=True)
    if filters.get("round_id"):
        qs = qs.filter(round_id=filters["round_id"])
    if filters.get("region"):
        qs = qs.filter(Q(region__iexact=filters["region"]) | Q(city__iexact=filters["region"]))
    if filters.get("community"):
        qs = qs.filter(household__community__iexact=filters["community"])
    if filters.get("source"):
        qs = qs.filter(source=filters["source"])
    if filters.get("consent_missing"):
        qs = qs.filter(consent_given=False)
    if protection_filtered(viewer, filters):
        qs = qs.filter(protection_concern=True)
    term = (filters.get("q") or "").strip()
    if term:
        condition = Q(code__icontains=term) | Q(legacy_code__icontains=term) | Q(household__code__icontains=term)
        if viewer.sensitive:
            condition |= Q(head_full_name__icontains=term)
        qs = qs.filter(condition)
    rows = list(qs.order_by("-created_at", "id"))
    if filters.get("needs_review"):
        # A roster row waiting for a decision, or a new household like a registered one.
        rows = [a for a in rows if a.n_review or a.possible_duplicate_ids]
    if filters.get("intervention"):
        rows = [a for a in rows if filters["intervention"] in (a.interventions or [])]
    return rows


def list_assessments_sync(charity, viewer: Viewer, filters: dict) -> dict:
    rows = filtered_rows(charity, viewer, filters)
    if protection_filtered(viewer, filters):
        log_access(
            charity, viewer, AssessmentAccessLog.Action.FILTER_PROTECTION, groups=["protection"], row_count=len(rows)
        )
    page = max(int(filters.get("page") or 1), 1)
    start = (page - 1) * PAGE_SIZE
    return {
        "count": len(rows),
        "page": page,
        "page_size": PAGE_SIZE,
        "results": [_summary(a, viewer) for a in rows[start : start + PAGE_SIZE]],
    }


def household_summary_sync(charity, viewer: Viewer, household_id) -> dict:
    """The household page's assessments section: the newest version and every version as list rows (code,
    date, round, interventions, counts; no special-category field), so loading a household page opens nothing and
    logs nothing. The full version is the detail (`GET /assessments/{id}`), logged there."""
    if not BeneficiaryHousehold.objects.filter(charity=charity, id=household_id).exists():
        raise HTTPException(status_code=404, detail="error.assessments.household_not_found")
    rows = list(
        HouseholdAssessment.objects.filter(charity=charity, household_id=household_id)
        .select_related("round", "household")
        .annotate(
            n_review=_waiting_rows(charity, viewer),
            n_members=Count("members"),
        )
        .order_by("-version")
    )
    latest = next((a for a in rows if a.is_latest), rows[0] if rows else None)
    return {
        "latest": {**_summary(latest, viewer), "member_count": latest.n_members} if latest else None,
        "versions": [_summary(a, viewer) for a in rows],
    }
