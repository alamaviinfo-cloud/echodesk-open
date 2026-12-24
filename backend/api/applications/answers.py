"""Validate what an applicant typed, question by question, and split it into
the application's answer snapshot and the values for the record's standard fields."""

import math
import re
from dataclasses import dataclass, field
from datetime import date

from apps.applications import catalog
from apps.applications.models import ApplicationFormField
from apps.common.email_address import EMAIL_RE

PHONE_RE = re.compile(r"^[0-9+()\-\s./]{7,30}$")
CUSTOM_TEXT_MAX = 1000
LONG_TEXT_MAX = 5000
MULTI_MAX = 50


class AnswerError(Exception):
    """One question's answer is missing or invalid (code + which question)."""

    def __init__(self, code: str, field_id: str):
        super().__init__(code)
        self.code = code
        self.field_id = field_id


@dataclass
class CollectedAnswers:
    answers: list[dict] = field(default_factory=list)
    # standard field key → cleaned value (only answered ones)
    mapped: dict = field(default_factory=dict)
    # standard field key → the question that filled it (for error messages)
    mapped_field_ids: dict = field(default_factory=dict)

    @property
    def applicant_name(self) -> str:
        return " ".join(str(self.mapped.get(k) or "").strip() for k in ("first_name", "last_name")).strip()

    @property
    def phone(self) -> str:
        return str(self.mapped.get("phone") or "")

    @property
    def email(self) -> str:
        return str(self.mapped.get("email") or "")


def _blank(raw) -> bool:
    return raw is None or (isinstance(raw, str) and not raw.strip()) or (isinstance(raw, list) and not raw)


def _text(raw, limit: int) -> str:
    if not isinstance(raw, (str, int, float)) or isinstance(raw, bool):
        raise ValueError
    text = str(raw).strip()
    if len(text) > limit:
        raise ValueError
    return text


def _number(raw, standard: catalog.StandardField | None):
    if isinstance(raw, bool):
        raise ValueError
    value = float(str(raw).replace(",", "."))
    # "nan" and "inf" parse as floats; neither is a number anyone typed, and JSON columns refuse them.
    if not math.isfinite(value):
        raise ValueError
    if standard:
        if not value.is_integer():
            raise ValueError
        value = int(value)
        low, high = standard.min_value, standard.max_value
        if (low is not None and value < low) or (high is not None and value > high):
            raise ValueError
        return value
    if abs(value) > 1e12:
        raise ValueError
    return int(value) if value.is_integer() else value


def _date(raw, standard: catalog.StandardField | None) -> str:
    day = date.fromisoformat(str(raw).strip())
    if not 1900 <= day.year <= 2100:
        raise ValueError
    if standard and standard.key == "date_of_birth" and day > date.today():
        raise ValueError
    return day.isoformat()


def _choice(raw, options: list[str]) -> str:
    if raw not in options:
        raise ValueError
    return raw


def _choices(raw, options: list[str]) -> list[str]:
    if not isinstance(raw, list) or len(raw) > MULTI_MAX or any(item not in options for item in raw):
        raise ValueError
    return list(dict.fromkeys(raw))


def _text_limit(f: ApplicationFormField, standard: catalog.StandardField | None) -> int:
    if standard:
        return standard.max_length
    return LONG_TEXT_MAX if f.field_type == "long_text" else CUSTOM_TEXT_MAX


def clean_value(f: ApplicationFormField, raw):
    """The stored value for one non-file answer, or None when unanswered."""
    standard = catalog.standard_field(f.form.kind, f.maps_to) if f.maps_to else None
    if f.field_type == "yes_no":
        if raw is None or raw == "":
            return None
        if not isinstance(raw, bool):
            raise ValueError
        return raw
    if _blank(raw):
        return None
    kind = f.field_type
    if kind == "email":
        text = _text(raw, 254).lower()
        if not EMAIL_RE.match(text):
            raise ValueError
        return text
    if kind == "phone":
        text = _text(raw, 50)
        if not PHONE_RE.match(text) or len(re.sub(r"\D", "", text)) < 7:
            raise ValueError
        return text
    if kind == "number":
        return _number(raw, standard)
    if kind == "date":
        return _date(raw, standard)
    if kind == "select":
        return _choice(raw, f.options or [])
    if kind == "multi_select":
        return _choices(raw, f.options or [])
    return _text(raw, _text_limit(f, standard))


def _sensitive(f: ApplicationFormField) -> bool:
    standard = catalog.standard_field(f.form.kind, f.maps_to) if f.maps_to else None
    return standard.sensitive if standard else f.is_sensitive


def snapshot(f: ApplicationFormField, value) -> dict:
    return {
        "field_id": str(f.id),
        "label": f.label,
        "field_type": f.field_type,
        "maps_to": f.maps_to,
        "sensitive": _sensitive(f),
        "value": value,
        "on_record": False,
    }


def collect(fields: list[ApplicationFormField], raw_answers: dict, file_counts: dict[str, int]) -> CollectedAnswers:
    """Validate every question in form order; raises AnswerError for the first problem.

    File questions are only checked for presence here (`file_counts` = uploads per field id);
    their snapshot values are filled in once the files are stored.
    """
    given = {str(k): v for k, v in (raw_answers or {}).items()}
    out = CollectedAnswers()
    for f in fields:
        field_id = str(f.id)
        if f.field_type == "file":
            if f.required and not file_counts.get(field_id):
                raise AnswerError("error.applications.answer_required", field_id)
            out.answers.append(snapshot(f, []))
            continue
        try:
            value = clean_value(f, given.get(field_id))
        except (ValueError, TypeError) as exc:
            raise AnswerError("error.applications.invalid_answer", field_id) from exc
        if value is None and f.required:
            raise AnswerError("error.applications.answer_required", field_id)
        out.answers.append(snapshot(f, value))
        if f.maps_to and value is not None:
            out.mapped[f.maps_to] = value
            out.mapped_field_ids[f.maps_to] = field_id
    return out
