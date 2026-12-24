"""Results: filters, per-question summaries, the response table, one response, and the responses linked to a person or
household (sync).

Versions are combined by question key: a question keeps its key across versions, so counts add up; questions
that only older versions asked come last (`removed`). Sensitive answers are counted for everyone but shown
(values, texts, points) only to `surveys.view_sensitive` holders.
"""

import statistics
from collections import Counter
from datetime import timedelta

from django.db.models import Count

from api.scoping import ensure_member_users_sync
from apps.autonotify.times import at_local, local
from apps.orphans import shield
from apps.surveys.models import Survey, SurveyResponse, SurveyVersion

from .access import SurveyAccess
from .conditions import is_missing
from .definition import MEDIA_TYPES, OPTION_TYPES, TEXT_TYPES, questions_of
from .errors import SurveyError
from .serialize import RESPONSE_RELATIONS, media_for, person, response_row

TEXT_SAMPLES = 20
MAX_POINTS = 500
MAX_LOCATIONS = 200
NUMERIC_TYPES = frozenset({"number", "rating", "likert"})


# ── filters ──


def check_filter_refs(charity, filters: dict) -> None:
    """Filter ids must be this organization's (a foreign id is refused, never just an empty result)."""
    if filters.get("collector_id"):
        ensure_member_users_sync(charity.id, [filters["collector_id"]])


def filtered(charity, survey: Survey, filters: dict):
    qs = SurveyResponse.objects.filter(charity=charity, survey=survey)
    if filters.get("version"):
        qs = qs.filter(version__number=filters["version"])
    if filters.get("date_from"):
        qs = qs.filter(submitted_at__gte=at_local(charity, filters["date_from"]))
    if filters.get("date_to"):
        qs = qs.filter(submitted_at__lt=at_local(charity, filters["date_to"] + timedelta(days=1)))
    for name in ("collector_id", "channel"):
        if filters.get(name):
            qs = qs.filter(**{name: filters[name]})
    if filters.get("location"):
        qs = qs.filter(location_label=filters["location"])
    return qs


# ── the questions of every version ──


def all_questions(survey: Survey) -> list[tuple[dict, dict, bool]]:
    """(section, question, removed) for the current version's questions in order, then those only older
    versions asked (from the newest version that had them)."""
    versions = list(
        SurveyVersion.objects.filter(survey=survey).order_by("-number").values_list("definition", flat=True)
    )
    seen: set[str] = set()
    out = []
    for index, definition in enumerate(versions):
        for section, question in questions_of(definition):
            if question["key"] not in seen:
                seen.add(question["key"])
                out.append((section, question, index > 0))
    return out


# ── per-question summaries ──


class Tally:
    def __init__(self, question: dict, section_key: str, removed: bool, hidden: bool):
        self.question = question
        self.section_key = section_key
        self.removed = removed
        self.hidden = hidden
        self.answered = 0
        self.options: Counter = Counter()
        self.numbers: list[float] = []
        self.texts: list[dict] = []
        self.dates: list[str] = []
        self.points: list[dict] = []

    def add(self, value, response_id, submitted_at) -> None:
        self.answered += 1
        if self.hidden:
            return
        kind = self.question["type"]
        if kind in ("single_choice", "dropdown", "likert"):
            self.options[value] += 1
        elif kind == "multiple_choice":
            self.options.update(value if isinstance(value, list) else [])
        elif kind == "yes_no":
            self.options["yes" if value is True else "no"] += 1
        elif kind == "date":
            self.dates.append(str(value))
        elif kind == "gps" and isinstance(value, dict) and len(self.points) < MAX_POINTS:
            self.points.append({"lat": value["lat"], "lng": value["lng"], "response_id": response_id})
        elif kind in TEXT_TYPES and len(self.texts) < TEXT_SAMPLES:
            self.texts.append({"response_id": response_id, "value": str(value), "submitted_at": submitted_at})
        if kind in NUMERIC_TYPES:
            number = self._number(value)
            if number is not None:
                self.numbers.append(number)

    def _number(self, value):
        if self.question["type"] == "likert":
            positions = {option["value"]: index + 1 for index, option in enumerate(self.question["options"])}
            return positions.get(value)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        return value

    def _option_rows(self) -> list[dict]:
        kind = self.question["type"]
        if kind == "yes_no":
            known = [{"value": "yes", "label": {}}, {"value": "no", "label": {}}]
        else:
            known = [{"value": o["value"], "label": o["label"]} for o in self.question["options"]]
        values = {row["value"] for row in known}
        # Values only an older version offered still count, under their bare value.
        extra = [{"value": value, "label": {}} for value in self.options if value not in values]
        return [{**row, "count": self.options.get(row["value"], 0)} for row in known + extra]

    def _stats(self) -> dict:
        numbers = self.numbers
        if not numbers:
            return {"count": 0, "mean": None, "min": None, "max": None, "median": None}
        return {
            "count": len(numbers),
            "mean": round(statistics.fmean(numbers), 3),
            "min": min(numbers),
            "max": max(numbers),
            "median": statistics.median(numbers),
        }

    def _distribution(self) -> list[dict]:
        counts = Counter(self.numbers)
        low, high = self.question["scale_min"], self.question["scale_max"]
        return [{"value": value, "count": counts.get(value, 0)} for value in range(low, high + 1)]

    def out(self) -> dict:
        kind = self.question["type"]
        result = {
            "key": self.question["key"],
            "type": kind,
            "text": self.question["text"],
            "section_key": self.section_key,
            "sensitive": self.question["sensitive"],
            "removed": self.removed,
            "answered": self.answered,
            "hidden": self.hidden,
            "media_count": self.answered if kind in MEDIA_TYPES else 0,
        }
        if self.hidden:
            return result
        if kind in OPTION_TYPES or kind == "yes_no":
            result["options"] = self._option_rows()
        if kind in NUMERIC_TYPES:
            result["stats"] = self._stats()
        if kind == "rating":
            result["distribution"] = self._distribution()
        if kind in TEXT_TYPES:
            result["texts"] = self.texts
        if kind == "date":
            result["dates"] = {"min": min(self.dates, default=None), "max": max(self.dates, default=None)}
        if kind == "gps":
            result["points"] = self.points
        return result


def _filter_options(charity, survey: Survey) -> dict:
    from apps.accounts.models import User

    responses = SurveyResponse.objects.filter(charity=charity, survey=survey)
    collector_ids = responses.exclude(collector=None).values_list("collector_id", flat=True).distinct()
    locations = (
        responses.exclude(location_label="")
        .values_list("location_label", flat=True)
        .distinct()
        .order_by("location_label")
    )
    return {
        "collectors": [person(user) for user in User.objects.filter(id__in=list(collector_ids)).order_by("first_name")],
        "locations": list(locations[:MAX_LOCATIONS]),
    }


def _versions(survey: Survey) -> list[dict]:
    rows = survey.versions.annotate(count=Count("responses")).order_by("-number")
    return [{"id": row.id, "number": row.number, "response_count": row.count} for row in rows]


def results_sync(charity, survey: Survey, access: SurveyAccess, filters: dict) -> dict:
    check_filter_refs(charity, filters)
    tallies = [
        Tally(question, section["key"], removed, hidden=question["sensitive"] and not access.sees_sensitive)
        for section, question, removed in all_questions(survey)
    ]
    channels: Counter = Counter()
    days: Counter = Counter()
    total = 0
    rows = (
        filtered(charity, survey, filters)
        .order_by("-submitted_at")
        .values_list("id", "channel", "submitted_at", "answers", "sensitive_answers")
    )
    for response_id, channel, submitted_at, answers, sensitive in rows.iterator(chunk_size=2000):
        total += 1
        channels[channel] += 1
        days[local(charity, submitted_at).date()] += 1
        # A sensitive answer (also one given while an older version marked the question sensitive) is shown only
        # to view_sensitive holders; a hidden card still counts it.
        sensitive = sensitive or {}
        shown = {**(answers or {}), **(sensitive if access.sees_sensitive else {})}
        for tally in tallies:
            value = shown.get(tally.question["key"])
            if is_missing(value) and tally.hidden:
                value = sensitive.get(tally.question["key"])
            if not is_missing(value):
                tally.add(value, response_id, submitted_at)
    return {
        "total": total,
        "by_channel": {name: channels.get(name, 0) for name in ("internal", "field", "public")},
        "by_day": [{"date": day, "count": count} for day, count in sorted(days.items())][-366:],
        "versions": _versions(survey),
        "filter_options": _filter_options(charity, survey),
        "questions": [tally.out() for tally in tallies],
    }


# ── the response table ──


def columns(survey: Survey) -> list[dict]:
    return [
        {"key": q["key"], "type": q["type"], "text": q["text"], "sensitive": q["sensitive"]}
        for _, q, _ in all_questions(survey)
    ]


def responses_sync(charity, survey: Survey, access: SurveyAccess, filters: dict, offset: int, limit: int) -> dict:
    check_filter_refs(charity, filters)
    qs = filtered(charity, survey, filters)
    page = list(qs.select_related(*RESPONSE_RELATIONS).order_by("-submitted_at")[offset : offset + limit])
    media = media_for(page)
    return {
        "items": [response_row(response, access, media) for response in page],
        "total": qs.count(),
        "columns": columns(survey),
    }


def get_response(charity, survey: Survey, response_id) -> SurveyResponse:
    response = (
        SurveyResponse.objects.filter(charity=charity, survey=survey, id=response_id)
        .select_related(*RESPONSE_RELATIONS)
        .first()
    )
    if response is None:
        raise SurveyError("response_not_found", 404)
    return response


def response_detail_sync(charity, survey: Survey, access: SurveyAccess, response_id) -> dict:
    response = get_response(charity, survey, response_id)
    return {**response_row(response, access, media_for([response])), "definition": response.version.definition}


# ── responses on a record (beneficiary, household) ──


def _preview(response: SurveyResponse) -> list[dict]:
    out = []
    for _, question in questions_of(response.version.definition):
        if question["sensitive"] or question["type"] in MEDIA_TYPES:
            continue
        value = (response.answers or {}).get(question["key"])
        if not is_missing(value):
            out.append({"key": question["key"], "text": question["text"], "value": value})
        if len(out) == 3:
            break
    return out


def record_responses_sync(charity, record: dict, offset: int, limit: int) -> dict:
    given = {key: value for key, value in record.items() if value}
    if len(given) != 1:
        raise SurveyError("record_required", 400)
    key, value = next(iter(given.items()))
    qs = SurveyResponse.objects.filter(charity=charity, **{key: value})
    if key == "beneficiary_id" and shield.hidden_child_ids([value]):
        qs = qs.none()  # a child with an orphan file (apps/orphans/shield.py)
    page = qs.select_related("survey", "version", "collector").order_by("-submitted_at")[offset : offset + limit]
    items = [
        {
            "id": response.id,
            "survey_id": response.survey_id,
            "survey_title": response.survey.title or {},
            "default_language": response.survey.default_language,
            "version_number": response.version.number,
            "channel": response.channel,
            "submitted_at": response.submitted_at,
            "collector_name": person(response.collector)["name"] if response.collector else "",
            "preview": _preview(response),
        }
        for response in page
    ]
    return {"items": items, "total": qs.count()}
