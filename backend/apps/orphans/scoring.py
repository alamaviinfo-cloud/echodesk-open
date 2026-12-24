"""The priority score: a ranking suggestion for the waiting list,
never a decision — no route accepts or refuses a child by it.

Five built-in criteria, each a raw number of points from the answers that gave them, scaled to the
organization's weight (`OrphanSettings.score_weights`, 0 = off):

- orphanhood — the file: the computed class, an elderly caregiver;
- financial — the assessment: income band, irregular income, debt, no other aid;
- family_size — the assessment: dependants per working member, a large household, elderly members ("total members",
  else the number of roster rows);
- housing — the assessment: rent, eviction risk, an unsafe or unhealthy home;
- health_education — the assessment: a disabled member, a member's health need (a chronic illness or a serious
  functional difficulty: one answer, 3 points, whichever it is), out-of-school children; the file: the child does
  not go to school.

Inputs are only the file and the household's LATEST assessment (`HouseholdAssessment.is_latest`). A household
without an assessment is "not scored": no number, no guess. Waiting time adds points when the score is read
(`waiting_points`), so the stored `base` does not age.

Never an input: the wellbeing form (monitoring tools must not feed the score), visits, protection records, consents,
documents.
"""

from datetime import date

from apps.assessments.sensitive import level_of

from . import choices as c
from .classify import age_on

CRITERIA = ("orphanhood", "financial", "family_size", "housing", "health_education")
DEFAULT_WEIGHTS = {"orphanhood": 30, "financial": 25, "family_size": 15, "housing": 15, "health_education": 15}
RAW_MAX = {"orphanhood": 12, "financial": 12, "family_size": 10, "housing": 10, "health_education": 10}
CLASS_POINTS = {
    c.OrphanClass.DOUBLE: 10,
    c.OrphanClass.BOTH_MISSING: 9,
    c.OrphanClass.PATERNAL: 8,
    c.OrphanClass.FATHER_MISSING: 7,
    c.OrphanClass.MATERNAL: 6,
    c.OrphanClass.ABANDONED: 5,
}
INCOME_POINTS = {"none": 5, "under_5000": 4, "5000_10000": 2, "10000_20000": 1}
REGULAR_INCOME = frozenset({"regular_job", "own_business", "state_aid"})
# Income sources that are themselves aid (apps/assessments/choices.py INCOME_SOURCES).
AID_INCOME = frozenset({"state_aid", "ngo_aid"})
HOUSING_PROBLEM_POINTS = {
    "eviction_risk": 4,
    "unsafe_building": 3,
    "overcrowded": 1,
    "damp": 1,
    "poor_sanitation": 1,
    "no_heating": 1,
}
SERIOUS_DIFFICULTY = frozenset({"a_lot_of_difficulty", "cannot_do"})
WG_FIELDS = tuple(
    f"wg_{name}" for name in ("seeing", "hearing", "walking", "remembering", "self_care", "communicating")
)
# A chronic illness or a serious functional difficulty (Washington Group) of a member: one health-level answer.
HEALTH_NEED = "health_need"
HEALTH_NEED_POINTS = 3
ELDERLY_CAREGIVER_AGE = 60
SCHOOL_AGES = (6, 17)


def weights_of(settings) -> dict[str, int]:
    """The organization's weights over the defaults (a key left out keeps its default)."""
    stored = settings.score_weights or {}
    return {key: int(stored.get(key, DEFAULT_WEIGHTS[key])) for key in CRITERIA}


def _file_answer(field: str, value, points: int) -> dict:
    return {"source": "file", "field": field, "level": "file", "value": value, "points": points}


def _answer(field: str, value, points: int) -> dict:
    return {"source": "assessment", "field": field, "level": level_of(field), "value": value, "points": points}


def _orphanhood(orphan, assessment, today: date) -> list[dict]:
    answers = []
    points = CLASS_POINTS.get(orphan.orphan_class, 0)
    answers.append(_file_answer("orphan_class", orphan.orphan_class, points))
    if orphan.caregiver_birth_year and today.year - orphan.caregiver_birth_year >= ELDERLY_CAREGIVER_AGE:
        answers.append(_file_answer("caregiver_birth_year", orphan.caregiver_birth_year, 2))
    return answers


def _financial(orphan, a, today: date) -> list[dict]:
    answers = []
    if a.monthly_income_band in INCOME_POINTS:
        answers.append(_answer("monthly_income_band", a.monthly_income_band, INCOME_POINTS[a.monthly_income_band]))
    sources = list(a.income_sources or [])
    if sources and not set(sources) & REGULAR_INCOME:
        answers.append(_answer("income_sources", sources, 2))
    if a.has_debt == "yes":
        answers.append(_answer("has_debt", "yes", 2))
    # "No other aid": only when the income part was answered (an empty list may just be unanswered), and not
    # when an income source is itself aid: that aid left out of `other_aid` is no "no other aid".
    if (a.monthly_income_band or sources) and not (a.other_aid or []) and not set(sources) & AID_INCOME:
        answers.append(_answer("other_aid", [], 3))
    return answers


def _members(a) -> int | None:
    """The household's size: "total members", else the roster's rows (the assessment list's people column counts the same way);
    None when neither is there."""
    if a.total_members is not None:
        return a.total_members
    return a.members.count() or None


def _family_size(orphan, a, today: date) -> list[dict]:
    answers = []
    members, working = _members(a), a.working_members
    if members is not None and working is not None:
        dependants = max(members - working, 0)
        if working == 0 and members >= 2:
            points = 7
        elif working and dependants / working >= 4:
            points = 6
        elif working and dependants / working >= 3:
            points = 4
        elif working and dependants / working >= 2:
            points = 2
        else:
            points = 0
        if points:
            answers.append(_answer("working_members", working, points))
    if members is not None and members >= 7:
        answers.append(_answer("total_members", members, 2))
    if a.elderly_over_60:
        answers.append(_answer("elderly_over_60", a.elderly_over_60, 1))
    return answers


def _housing(orphan, a, today: date) -> list[dict]:
    answers = []
    if a.housing_type == "rent":
        answers.append(_answer("housing_type", "rent", 3))
    problems = [p for p in (a.housing_problems or []) if p in HOUSING_PROBLEM_POINTS]
    if problems:
        answers.append(_answer("housing_problems", problems, sum(HOUSING_PROBLEM_POINTS[p] for p in problems)))
    if a.heating == "none" and "no_heating" not in problems:
        answers.append(_answer("heating", "none", 1))
    return answers


def _health_education(orphan, a, today: date) -> list[dict]:
    answers = []
    if a.members_with_disability:
        answers.append(_answer("members_with_disability", a.members_with_disability, 3))
    if _health_need(a):
        # One answer for any health need of a member, whichever it is: a caller who may not see health answers reads
        # the total, so the points must never tell a chronic illness from a functional difficulty.
        answers.append(
            {
                "source": "assessment",
                "field": HEALTH_NEED,
                "level": "health",
                "value": True,
                "points": HEALTH_NEED_POINTS,
            }
        )
    if a.school_age_out_of_school:
        answers.append(_answer("school_age_out_of_school", a.school_age_out_of_school, 2))
    age = age_on(orphan.child.date_of_birth, today)
    if orphan.attends_school is False and age is not None and SCHOOL_AGES[0] <= age <= SCHOOL_AGES[1]:
        answers.append(_file_answer("attends_school", False, 2))
    return answers


def _health_need(a) -> bool:
    return a.chronic_illness == "yes" or any(getattr(a, name) in SERIOUS_DIFFICULTY for name in WG_FIELDS)


_RULES = {
    "orphanhood": _orphanhood,
    "financial": _financial,
    "family_size": _family_size,
    "housing": _housing,
    "health_education": _health_education,
}


def evaluate(orphan, assessment, settings, today: date) -> tuple[int | None, dict]:
    """(base score or None, explanation). Pure: reads only the file, its child and the given assessment (with the
    number of its roster rows)."""
    if assessment is None:
        return None, {"scored": False, "missing": "assessment", "criteria": []}
    weights = weights_of(settings)
    criteria, base = [], 0
    for key in CRITERIA:
        answers = _RULES[key](orphan, assessment, today)
        raw = min(sum(answer["points"] for answer in answers), RAW_MAX[key])
        points = round(weights[key] * raw / RAW_MAX[key]) if weights[key] else 0
        base += points
        criteria.append(
            {"key": key, "weight": weights[key], "raw": raw, "max": RAW_MAX[key], "points": points, "answers": answers}
        )
    explanation = {
        "scored": True,
        "criteria": criteria,
        "assessment": {
            "id": str(assessment.id),
            "code": assessment.code,
            "version": assessment.version,
            "visit_date": assessment.visit_date.isoformat() if assessment.visit_date else None,
        },
    }
    return base, explanation


def waiting_points(orphan, settings, today: date) -> int:
    """Points for the time on the waiting list: per full month (30 days), up to the cap."""
    if not orphan.waiting_since:
        return 0
    months = max((today - orphan.waiting_since).days, 0) // 30
    return min(months * settings.waiting_points_per_month, settings.waiting_points_max)


def latest_assessment(orphan):
    from apps.assessments.models import HouseholdAssessment

    return HouseholdAssessment.objects.filter(household_id=orphan.household_id, is_latest=True).first()


def recompute(orphan, *, settings=None, today: date | None = None):
    """Store the file's score again (file saved, a new assessment version, settings changed)."""
    from .codes import settings_for
    from .dates import charity_today
    from .models import OrphanScore

    settings = settings or settings_for(orphan.charity)
    today = today or charity_today(orphan.charity)
    assessment = latest_assessment(orphan)
    base, explanation = evaluate(orphan, assessment, settings, today)
    row, _ = OrphanScore.objects.update_or_create(
        orphan=orphan,
        defaults={
            "charity_id": orphan.charity_id,
            "scored": base is not None,
            "base": base,
            "explanation": explanation,
            "assessment": assessment,
        },
    )
    return row


def recompute_household(household_id) -> int:
    from .models import OrphanFile

    files = list(OrphanFile.objects.filter(household_id=household_id).select_related("child", "charity"))
    for orphan in files:
        recompute(orphan)
    return len(files)


def recompute_charity(charity) -> int:
    from .codes import settings_for
    from .dates import charity_today
    from .models import OrphanFile

    settings, today = settings_for(charity), charity_today(charity)
    files = list(OrphanFile.objects.filter(charity=charity).select_related("child", "charity"))
    for orphan in files:
        recompute(orphan, settings=settings, today=today)
    return len(files)


def total(orphan, score, settings, today: date) -> int | None:
    """Base + waiting points, None when not scored."""
    if score is None or not score.scored or score.base is None:
        return None
    return score.base + waiting_points(orphan, settings, today)
