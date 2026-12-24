"""Shared builders of the survey tests: a small form with a free text, show-if rules and a sensitive question."""

import uuid

from apps.surveys.models import Survey, SurveyVersion
from tests.task_helpers import url

NEEDS = [{"value": "food", "label": {"en": "Food"}}, {"value": "health", "label": {"en": "Health"}}]
SCHOOLS = [{"value": "a", "label": {"en": "School A"}}, {"value": "b", "label": {"en": "School B"}}]
HAS_CHILDREN = {"question": "q_has_children", "op": "equals", "value": True}

# `q_name` and `q_comment` are free texts, so their answers are sensitive without anyone marking them.
ANSWERS = {
    "q_name": "Mary",
    "q_has_children": False,
    "q_needs": ["food"],
    "q_rating": 4,
    "q_comment": "Private comment",
}


def question(key: str, kind: str, text: str = "Question", **extra) -> dict:
    return {"key": key, "type": kind, "text": {"en": text}, **extra}


def form(*extra: dict) -> dict:
    questions = [
        question("q_name", "short_text", required=True),
        question("q_has_children", "yes_no", required=True),
        question("q_children", "number", required=True, min=0, max=20, integer=True, show_if=HAS_CHILDREN),
        question("q_needs", "multiple_choice", options=NEEDS),
        question("q_rating", "rating", scale_min=1, scale_max=5),
        question("q_comment", "long_text"),
        question("q_faith", "single_choice", options=SCHOOLS, sensitive=True),
        *extra,
    ]
    school = question("q_school", "single_choice", options=SCHOOLS, required=True)
    return {
        "sections": [
            {"key": "s_main", "title": {"en": "Main"}, "questions": questions},
            {"key": "s_school", "title": {"en": "School"}, "show_if": HAS_CHILDREN, "questions": [school]},
        ]
    }


def new_survey(charity, user, *extra_questions: dict, status: str = "open", **settings) -> Survey:
    from api.surveys import surveys

    survey = surveys.create_sync(
        charity,
        user,
        {"title": {"en": "Household survey"}, "purpose": "needs_assessment", "languages": ["en", "ar"],
         "default_language": "en", "template": "blank"},
    )  # fmt: skip
    surveys.save_definition_sync(charity, user, survey.id, {"definition": form(*extra_questions)})
    Survey.objects.filter(id=survey.id).update(status=status, **{"field_enabled": True, **settings})
    return Survey.objects.select_related("charity").get(id=survey.id)


def survey_url(charity, survey=None, suffix: str = "") -> str:
    return url(charity, f"/surveys/{survey.id}{suffix}" if survey else f"/surveys{suffix}")


def answer_body(survey, **extra) -> dict:
    version = SurveyVersion.objects.filter(survey=survey).order_by("-number").first()
    return {
        "client_uuid": str(uuid.uuid4()),
        "version_id": str(version.id),
        "channel": "field",
        "language": "en",
        "answers": dict(ANSWERS),
        **extra,
    }
