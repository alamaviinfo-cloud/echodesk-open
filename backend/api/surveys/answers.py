"""Validate what a respondent sent against the version they filled, question by question.

Unknown keys are ignored (a device may hold an older copy of the form); answers to questions the show-if rules
hide are dropped; required questions must be answered only when visible. Sensitive questions' answers are split
off into `sensitive` (stored apart, `SurveyResponse.sensitive_answers`).
"""

import math
from dataclasses import dataclass, field
from datetime import date
from uuid import UUID

from . import conditions
from .definition import MEDIA_TYPES, questions_of

SHORT_TEXT_MAX = 500
LONG_TEXT_MAX = 5000


class AnswerError(Exception):
    """One question's answer is missing or invalid (code + which question)."""

    def __init__(self, code: str, question_key: str):
        super().__init__(code)
        self.code = code
        self.question_key = question_key


@dataclass
class CleanAnswers:
    answers: dict = field(default_factory=dict)
    sensitive: dict = field(default_factory=dict)
    # question key → media id, for the photo/signature answers to attach.
    media: dict = field(default_factory=dict)
    # The first GPS answer (lat, lng), kept on the response for filters and maps.
    location: tuple[float, float] | None = None


def _text(raw, limit: int) -> str | None:
    if not isinstance(raw, str):
        raise ValueError
    text = raw.strip()
    if len(text) > limit:
        raise ValueError
    return text or None


def _number(raw, question: dict):
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
        raise ValueError
    if abs(raw) > 1e12:
        raise ValueError
    if question["integer"] and not float(raw).is_integer():
        raise ValueError
    low, high = question["min"], question["max"]
    if (low is not None and raw < low) or (high is not None and raw > high):
        raise ValueError
    return int(raw) if float(raw).is_integer() else raw


def _choice(raw, question: dict) -> str:
    if raw not in {option["value"] for option in question["options"]}:
        raise ValueError
    return raw


def _choices(raw, question: dict) -> list[str] | None:
    allowed = {option["value"] for option in question["options"]}
    if not isinstance(raw, list) or any(not isinstance(item, str) or item not in allowed for item in raw):
        raise ValueError
    chosen = list(dict.fromkeys(raw))
    if not chosen:
        return None
    low, high = question["min"], question["max"]
    if (low is not None and len(chosen) < low) or (high is not None and len(chosen) > high):
        raise ValueError
    return chosen


def _rating(raw, question: dict) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not float(raw).is_integer():
        raise ValueError
    if not question["scale_min"] <= raw <= question["scale_max"]:
        raise ValueError
    return int(raw)


def _date(raw) -> str:
    if not isinstance(raw, str):
        raise ValueError
    day = date.fromisoformat(raw.strip())
    if not 1900 <= day.year <= 2100:
        raise ValueError
    return day.isoformat()


def _coordinate(raw, limit: float) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw) or abs(raw) > limit:
        raise ValueError
    return round(float(raw), 7)


def _gps(raw) -> dict:
    if not isinstance(raw, dict):
        raise ValueError
    accuracy = raw.get("accuracy")
    if accuracy is not None and (
        isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)) or not 0 <= accuracy < 1e7
    ):
        raise ValueError
    return {
        "lat": _coordinate(raw.get("lat"), 90),
        "lng": _coordinate(raw.get("lng"), 180),
        "accuracy": round(float(accuracy), 1) if accuracy is not None else None,
    }


def _media(raw) -> dict:
    if not isinstance(raw, dict):
        raise ValueError
    return {"media_id": str(UUID(str(raw.get("media_id"))))}


def clean_value(question: dict, raw):
    """The stored value of one answer, or None when unanswered; ValueError/TypeError when invalid."""
    if conditions.is_missing(raw):
        return None
    kind = question["type"]
    if kind == "short_text":
        return _text(raw, SHORT_TEXT_MAX)
    if kind == "long_text":
        return _text(raw, LONG_TEXT_MAX)
    if kind == "number":
        return _number(raw, question)
    if kind in ("single_choice", "dropdown", "likert"):
        return _choice(raw, question)
    if kind == "multiple_choice":
        return _choices(raw, question)
    if kind == "rating":
        return _rating(raw, question)
    if kind == "yes_no":
        if not isinstance(raw, bool):
            raise ValueError
        return raw
    if kind == "date":
        return _date(raw)
    if kind == "gps":
        return _gps(raw)
    if kind in MEDIA_TYPES:
        return _media(raw)
    raise ValueError


def _cleaned(definition: dict, raw_answers: dict) -> dict:
    """Every known answer validated (hidden ones too: they decide nothing once dropped, but junk is refused)."""
    out = {}
    for _, question in questions_of(definition):
        key = question["key"]
        if key not in raw_answers:
            continue
        try:
            value = clean_value(question, raw_answers[key])
        except (ValueError, TypeError) as exc:
            raise AnswerError("error.surveys.invalid_answer", key) from exc
        if value is not None:
            out[key] = value
    return out


def collect(definition: dict, raw_answers) -> CleanAnswers:
    """Validate in form order; raises AnswerError for the first problem."""
    if not isinstance(raw_answers, dict):
        raise AnswerError("error.surveys.invalid_answer", "")
    cleaned = _cleaned(definition, {str(key): value for key, value in raw_answers.items()})
    visible, kept = conditions.visible_answers(definition, cleaned)
    out = CleanAnswers()
    for _, question in questions_of(definition):
        key = question["key"]
        if key not in visible:
            continue
        value = kept.get(key)
        if value is None:
            if question["required"]:
                raise AnswerError("error.surveys.answer_required", key)
            continue
        (out.sensitive if question["sensitive"] else out.answers)[key] = value
        if question["type"] in MEDIA_TYPES:
            out.media[key] = value["media_id"]
        if question["type"] == "gps" and out.location is None and not question["sensitive"]:
            out.location = (value["lat"], value["lng"])
    return out
