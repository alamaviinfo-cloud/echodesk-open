"""Turn an application's standard answers into the module's own records.

Creation goes through the volunteer and beneficiary modules' create services and
schemas (never a second copy of their rules); this file only translates form
answers into their input. Everything runs inside the caller's transaction.
"""

from datetime import datetime, timezone

from pydantic import ValidationError

from api.applications.answers import AnswerError
from api.beneficiaries import services as beneficiary_services
from api.beneficiaries.schemas import BeneficiaryCreate, HouseholdCreate
from api.volunteers import services as volunteer_services
from api.volunteers.schemas import VolunteerCreate
from apps.applications import catalog
from apps.beneficiaries.models import Beneficiary, BeneficiaryHousehold
from apps.orphans.duplicates import report_second_records
from apps.volunteers import minors
from apps.volunteers.models import Volunteer, VolunteerLanguage, VolunteerSkill

MAX_LIST_ITEMS = 10


def _split_list(text) -> list[str]:
    items = [item.strip() for item in str(text or "").replace(";", ",").split(",")]
    return list(dict.fromkeys(item for item in items if item))[:MAX_LIST_ITEMS]


def _values_for(kind: str, mapped: dict, *targets: str) -> dict:
    """{model_field: value} of the mapped answers landing on `targets`."""
    out = {}
    for key, value in mapped.items():
        standard = catalog.standard_field(kind, key)
        if standard and standard.target in targets:
            out[standard.model_field] = value
    return out


def _validated(schema, data: dict, kind: str, collected) -> dict:
    """The module's own create schema checks the values; a refusal points at the question."""
    try:
        return schema.model_validate(data).model_dump(exclude_unset=True)
    except ValidationError as exc:
        model_field = str(exc.errors()[0]["loc"][0]) if exc.errors() else ""
        key = next(
            (k for k in collected.mapped if catalog.standard_field(kind, k).model_field == model_field),
            "",
        )
        raise AnswerError("error.applications.invalid_answer", collected.mapped_field_ids.get(key, "")) from exc


# ── volunteers ──


def volunteer_input(collected) -> tuple[dict, list[str], list[str]]:
    mapped = collected.mapped
    data = _values_for("volunteer", mapped, catalog.ON_VOLUNTEER)
    photo_release = data.pop("agreed_photo_release", None)
    data.update(agreed_data_privacy=True, consent_channel="online_form")
    if photo_release:
        data["agreed_photo_release"] = True
    data = _validated(VolunteerCreate, data, "volunteer", collected)
    if minors.is_under_minimum_age(data.get("date_of_birth")):
        # No volunteers under 18. The refusal points at the date-of-birth question.
        raise AnswerError(minors.UNDER_MINIMUM_AGE, collected.mapped_field_ids.get("date_of_birth", ""))
    return data, _split_list(mapped.get("skills")), _split_list(mapped.get("languages"))


def create_volunteer(charity, collected) -> Volunteer:
    data, skills, languages = volunteer_input(collected)
    volunteer = volunteer_services.create_volunteer_sync(charity, data, None)
    for order, name in enumerate(skills):
        VolunteerSkill.objects.create(volunteer=volunteer, name=name[:150], sort_order=order)
    for order, language in enumerate(languages):
        VolunteerLanguage.objects.create(volunteer=volunteer, language=language[:100], sort_order=order)
    return volunteer


# ── beneficiaries ──


def beneficiary_input(collected) -> tuple[dict, dict]:
    mapped = collected.mapped
    person = _values_for("beneficiary", mapped, catalog.ON_BENEFICIARY, catalog.ON_BENEFICIARY_AND_HOUSEHOLD)
    household = _values_for("beneficiary", mapped, catalog.ON_HOUSEHOLD, catalog.ON_BENEFICIARY_AND_HOUSEHOLD)
    household.update(head_name=collected.applicant_name or person.get("first_name", ""))
    if person.get("community"):
        household["community"] = person["community"]
    person = _validated(BeneficiaryCreate, person, "beneficiary", collected)
    household = _validated(HouseholdCreate, household, "beneficiary", collected)
    return person, household


def create_beneficiary(charity, collected) -> tuple[Beneficiary, BeneficiaryHousehold]:
    person, household = beneficiary_input(collected)
    household["consent_given_at"] = datetime.now(timezone.utc)
    created_household = beneficiary_services._create_household_sync(charity, None, household)
    person.update(household_id=created_household["id"], is_head=True, relation="head", consent_data=True, source="self")
    created = beneficiary_services._create_beneficiary_sync(charity, None, person)
    beneficiary = Beneficiary.objects.select_related("household").get(id=created["id"])
    return beneficiary, beneficiary.household


# ── merging into an existing record (blank fields only) ──


def _keys(kind: str, model_fields: list[str]) -> list[str]:
    by_field = {f.model_field: f.key for f in catalog.CATALOG[kind].values()}
    return [by_field[name] for name in model_fields if name in by_field]


def _fill_blanks(instance, values: dict) -> list[str]:
    changed = []
    for model_field, value in values.items():
        current = getattr(instance, model_field, None)
        if value in (None, "", []) or current not in (None, "", [], False):
            continue
        setattr(instance, model_field, value)
        changed.append(model_field)
    return changed


def merge_into_volunteer(volunteer: Volunteer, collected) -> list[str]:
    """Copy answers into the volunteer's empty fields (never overwrites what staff already have);
    returns the standard keys that were copied."""
    values = _values_for("volunteer", collected.mapped, catalog.ON_VOLUNTEER)
    values.pop("email", None)
    if values.pop("agreed_photo_release", None) and not volunteer.agreed_photo_release_at:
        values["agreed_photo_release_at"] = datetime.now(timezone.utc)
    changed = _fill_blanks(volunteer, values)
    if changed:
        volunteer.save()
    known_skills = {s.lower() for s in volunteer.skills.values_list("name", flat=True)}
    for name in _split_list(collected.mapped.get("skills")):
        if name.lower() not in known_skills:
            VolunteerSkill.objects.create(volunteer=volunteer, name=name[:150])
    known_languages = {s.lower() for s in volunteer.languages.values_list("language", flat=True)}
    for language in _split_list(collected.mapped.get("languages")):
        if language.lower() not in known_languages:
            VolunteerLanguage.objects.create(volunteer=volunteer, language=language[:100])
    return _keys("volunteer", changed)


def merge_into_beneficiary(beneficiary: Beneficiary, collected) -> list[str]:
    mapped = collected.mapped
    person = _values_for("beneficiary", mapped, catalog.ON_BENEFICIARY, catalog.ON_BENEFICIARY_AND_HOUSEHOLD)
    tags = person.pop("tags", None) or []
    changed = _fill_blanks(beneficiary, person)
    new_tags = [tag for tag in tags if tag not in (beneficiary.tags or [])]
    if new_tags:
        beneficiary.tags = [*(beneficiary.tags or []), *new_tags]
        changed.append("tags")
    if not beneficiary.consent_data_at:
        beneficiary.consent_data_at = datetime.now(timezone.utc)
        changed.append("consent_data_at")
    if changed:
        beneficiary.save()
    if "national_id_number" in changed:
        # The merge fills in a number that a hidden child may have too: only the child's team hears of it.
        report_second_records(beneficiary.charity, [beneficiary])
    household = beneficiary.household
    if household is not None:
        values = _values_for("beneficiary", mapped, catalog.ON_HOUSEHOLD, catalog.ON_BENEFICIARY_AND_HOUSEHOLD)
        household_changed = _fill_blanks(household, values)
        if household_changed:
            household.save()
            changed.extend(household_changed)
    return _keys("beneficiary", changed)
