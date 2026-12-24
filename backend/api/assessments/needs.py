"""The needs map: the six questions the paper form was made to answer, as ready filters over the newest assessment of
every household.

Each filter names households and, where the question is about people, the people in them (children, mothers,
women). Counts by region and community carry numbers only; the list behind a count names people only for viewers
who may see the roster.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from apps.assessments.models import AssessmentMember, AssessmentRound, HouseholdAssessment

from .access import Viewer
from .roster import hidden_children, shown_link

CHILD_SPONSOR = {"orphan_sponsorship", "education_support"}
MOTHER_NEEDS = {"vocational_training", "new_business", "business_support", "employment"}
MOTHER_INTERVENTIONS = {"vocational_training", "income_project"}
SERVICES = ("health", "housing", "education_support", "psychosocial")
LIVELIHOOD = {"livelihood", "income_project"}
WOMAN_MIN_AGE = 15

FILTER_KEYS = ("children_support", "mothers_livelihood", "monthly_food", "hygiene_winter", "services", "livelihood")
NO_REGION = ""


@dataclass
class Hit:
    assessment: HouseholdAssessment
    people: list[AssessmentMember] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


def _age(member: AssessmentMember, today: date) -> int | None:
    return today.year - member.birth_year if member.birth_year else None


def mother_of(a: HouseholdAssessment, members: list[AssessmentMember]) -> AssessmentMember | None:
    """The children's mother on the roster: the head when the head is the mother, else the head's wife, else a
    woman heading the household."""
    female = [m for m in members if m.gender == "female"]
    for m in female:
        if m.relation == "head" and a.head_relation_to_children == "mother":
            return m
    for m in female:
        if m.relation == "spouse":
            return m
    return next((m for m in female if m.relation == "head"), None)


def _children_support(a, members, today) -> Hit | None:
    children = [m for m in members if (age := _age(m, today)) is not None and age < 18]
    if CHILD_SPONSOR & set(a.interventions or []):
        return Hit(a, children) if children else Hit(a, [])
    out_of_school = [m for m in children if m.school_work == "out_of_school"]
    return Hit(a, out_of_school) if out_of_school else None


def _mothers_livelihood(a, members, today) -> Hit | None:
    if not (MOTHER_NEEDS & set(a.mother_needs or []) or MOTHER_INTERVENTIONS & set(a.interventions or [])):
        return None
    mother = mother_of(a, members)
    return Hit(a, [mother] if mother else [])


def _monthly_food(a, members, today) -> Hit | None:
    if "monthly_food" in (a.interventions or []) or a.meal_skipping == "often" or a.food_access == "insufficient":
        return Hit(a, _heads(members))
    return None


def _hygiene_winter(a, members, today) -> Hit | None:
    kits = {"hygiene_kit", "winter_kit"} & set(a.interventions or [])
    if not kits:
        return None
    women = [m for m in members if m.gender == "female" and ((_age(m, today) or WOMAN_MIN_AGE) >= WOMAN_MIN_AGE)]
    return Hit(a, women, sorted(kits))


def _services(a, members, today) -> Hit | None:
    kinds = [kind for kind in SERVICES if kind in (a.interventions or [])]
    return Hit(a, _heads(members), kinds) if kinds else None


def _livelihood(a, members, today) -> Hit | None:
    return Hit(a, _heads(members)) if LIVELIHOOD & set(a.interventions or []) else None


def _heads(members):
    return [m for m in members if m.relation == "head"][:1]


FILTERS = {
    "children_support": _children_support,
    "mothers_livelihood": _mothers_livelihood,
    "monthly_food": _monthly_food,
    "hygiene_winter": _hygiene_winter,
    "services": _services,
    "livelihood": _livelihood,
}
# Filters whose answer is people (the count is people); the rest count households.
PEOPLE_FILTERS = {"children_support", "mothers_livelihood", "hygiene_winter"}


def _latest(charity, round_id=None):
    qs = (
        HouseholdAssessment.objects.filter(charity=charity, is_latest=True)
        .select_related("household", "round")
        .prefetch_related("members")
        .only(
            "id",
            "code",
            "version",
            "region",
            "city",
            "interventions",
            "mother_needs",
            "meal_skipping",
            "food_access",
            "head_relation_to_children",
            "round_id",
            "household_id",
            "round__code_prefix",
            "round__name",
            "household__code",
            "household__community",
            "household__head_name",
        )
    )
    if round_id:
        qs = qs.filter(round_id=round_id)
    return list(qs)


def region_of(a: HouseholdAssessment) -> str:
    return (a.region or a.city or NO_REGION).strip()


def hits_for(charity, key: str, round_id=None, region=None, community=None) -> list[Hit]:
    check = FILTERS[key]
    today = date.today()
    hits = []
    for a in _latest(charity, round_id):
        if region is not None and region_of(a).casefold() != region.casefold():
            continue
        if community is not None and (a.household.community or "").casefold() != community.casefold():
            continue
        hit = check(a, list(a.members.all()), today)
        if hit is not None:
            hits.append(hit)
    return hits


def summary_sync(charity, round_id=None) -> dict:
    """Counts only: per filter households and people, by region and by community, with the round's target."""
    round_ = AssessmentRound.objects.filter(charity=charity, id=round_id).first() if round_id else None
    today = date.today()
    latest = _latest(charity, round_id)
    out = []
    for key, check in FILTERS.items():
        by_region: dict = defaultdict(lambda: [0, 0])
        by_community: dict = defaultdict(lambda: [0, 0])
        sub: dict = defaultdict(int)
        households = people = 0
        for a in latest:
            hit = check(a, list(a.members.all()), today)
            if hit is None:
                continue
            households += 1
            people += len(hit.people)
            for bucket, name in ((by_region, region_of(a)), (by_community, (a.household.community or "").strip())):
                bucket[name][0] += 1
                bucket[name][1] += len(hit.people)
            for tag in hit.tags:
                sub[tag] += 1
        counted = people if key in PEOPLE_FILTERS else households
        target = (round_.targets or {}).get(key) if round_ else None
        out.append(
            {
                "key": key,
                "unit": "people" if key in PEOPLE_FILTERS else "households",
                "households": households,
                "people": people,
                "count": counted,
                "target": target,
                "by_region": _buckets(by_region),
                "by_community": _buckets(by_community),
                "sub": dict(sub),
            }
        )
    return {
        "round_id": round_id,
        "filters": out,
        "assessed_households": len(latest),
    }


def _buckets(bucket: dict) -> list[dict]:
    return sorted(
        ({"name": name, "households": counts[0], "people": counts[1]} for name, counts in bucket.items()),
        key=lambda row: (-row["households"], row["name"]),
    )


def list_sync(charity, viewer: Viewer, key: str, round_id=None, region=None, community=None) -> dict:
    """The households and people behind a count. Names, ages and genders only for roster readers."""
    today = date.today()
    hits = hits_for(charity, key, round_id, region, community)
    sees_names = viewer.sensitive
    hidden = hidden_children([m.beneficiary_id for hit in hits for m in hit.people], viewer.children)
    rows = []
    for hit in hits:
        a = hit.assessment
        rows.append(
            {
                "assessment_id": a.id,
                "code": a.code,
                "household_id": a.household_id,
                "household_code": a.household.code,
                "head_name": a.household.head_name if (viewer.sensitive or viewer.beneficiaries_view) else "",
                "region": region_of(a),
                "community": a.household.community,
                "tags": hit.tags,
                "people": [
                    {
                        "member_id": m.id,
                        "beneficiary_id": shown_link(m, viewer.links, hidden)[0],
                        "name": m.full_name if sees_names else "",
                        "age": _age(m, today) if sees_names else None,
                        "match_status": shown_link(m, viewer.links, hidden)[1],
                    }
                    for m in hit.people
                ],
            }
        )
    return {
        "key": key,
        "households": len(rows),
        "people": sum(len(r["people"]) for r in rows),
        "names_hidden": not sees_names,
        "links_hidden": not viewer.links,
        "results": rows,
    }
