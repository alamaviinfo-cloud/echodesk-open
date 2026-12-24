"""A survey version's definition: sections of questions, their types, texts in several languages and the
show-if rules. `normalize(raw, languages, default_language, public=…)` checks a definition the builder sent and
returns it in its canonical shape, or raises `DefinitionError(code, key)` naming the section/question at fault.

The frontend applies the same rules as this file and `conditions.py`; keep both sides in step.
"""

import math
import re
from dataclasses import dataclass

LANGUAGES = ("en", "tr", "ar")
KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
OPTION_VALUE_RE = re.compile(r"^[a-z0-9_]{1,40}$")

MAX_SECTIONS = 50
MAX_QUESTIONS = 300
MAX_QUESTIONS_PER_SECTION = 100
MAX_OPTIONS = 100
MAX_CONDITIONS = 10
TEXT_MAX = 1000
HELP_MAX = 500
OPTION_LABEL_MAX = 200
SECTION_TITLE_MAX = 300

CHOICE_TYPES = frozenset({"single_choice", "dropdown", "likert"})
OPTION_TYPES = CHOICE_TYPES | {"multiple_choice"}
TEXT_TYPES = frozenset({"short_text", "long_text"})
MEDIA_TYPES = frozenset({"photo", "signature"})
QUESTION_TYPES = frozenset(
    {
        "short_text",
        "long_text",
        "number",
        "single_choice",
        "multiple_choice",
        "dropdown",
        "rating",
        "likert",
        "yes_no",
        "date",
        "gps",
        "photo",
        "signature",
    }
)

PRESENCE_OPS = frozenset({"answered", "not_answered"})
NUMERIC_OPS = frozenset({"gt", "gte", "lt", "lte"})
# Which operators a condition may use on each type of referenced question.
OPS_BY_TYPE = {
    "single_choice": {"equals", "not_equals", "in", "not_in"} | PRESENCE_OPS,
    "dropdown": {"equals", "not_equals", "in", "not_in"} | PRESENCE_OPS,
    "likert": {"equals", "not_equals", "in", "not_in"} | NUMERIC_OPS | PRESENCE_OPS,
    "multiple_choice": {"contains", "in", "not_in"} | PRESENCE_OPS,
    "yes_no": {"equals", "not_equals"} | PRESENCE_OPS,
    "number": {"equals", "not_equals"} | NUMERIC_OPS | PRESENCE_OPS,
    "rating": {"equals", "not_equals"} | NUMERIC_OPS | PRESENCE_OPS,
    "short_text": {"equals", "not_equals", "contains"} | PRESENCE_OPS,
    "long_text": {"equals", "not_equals", "contains"} | PRESENCE_OPS,
    "date": NUMERIC_OPS | PRESENCE_OPS,
    "gps": PRESENCE_OPS,
    "photo": PRESENCE_OPS,
    "signature": PRESENCE_OPS,
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class DefinitionError(Exception):
    """The definition is not acceptable: an error code and the section/question key it is about."""

    def __init__(self, code: str, key: str = ""):
        super().__init__(code)
        self.code = code
        self.key = key


def _fail(code: str, key: str = ""):
    raise DefinitionError(f"error.surveys.{code}", key)


# ── texts ──


def localized(raw, *, limit: int, key: str = "") -> dict:
    """{"en": …, "tr": …, "ar": …} with known languages only, trimmed, empty ones dropped."""
    if raw is None:
        return {}
    if isinstance(raw, str):
        raw = {"en": raw}
    if not isinstance(raw, dict):
        _fail("invalid_text", key)
    out = {}
    for language, text in raw.items():
        if language not in LANGUAGES:
            continue
        if text is None:
            continue
        if not isinstance(text, str):
            _fail("invalid_text", key)
        text = text.strip()
        if len(text) > limit:
            _fail("text_too_long", key)
        if text:
            out[language] = text
    return out


def text_in(texts: dict, language: str, default_language: str) -> str:
    """The text in the asked language, falling back to the default one."""
    return (texts or {}).get(language) or (texts or {}).get(default_language) or ""


def check_languages(languages, default_language) -> tuple[list[str], str]:
    if not isinstance(languages, list) or not languages:
        _fail("invalid_languages")
    cleaned = [language for language in LANGUAGES if language in set(languages)]
    if len(cleaned) != len(set(languages)):
        _fail("invalid_languages")
    if default_language not in cleaned:
        _fail("invalid_languages")
    return cleaned, default_language


# ── questions ──


@dataclass
class Context:
    default_language: str
    public: bool
    seen_keys: set
    # key → normalized question, in the order they appeared (conditions may only look back).
    earlier: dict


def _number_or_none(raw, key: str):
    if raw is None or raw == "":
        return None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
        _fail("invalid_question", key)
    return raw


def _options(raw, key: str, default_language: str) -> list[dict]:
    if not isinstance(raw, list) or not 2 <= len(raw) <= MAX_OPTIONS:
        _fail("options_required", key)
    out, values = [], set()
    for option in raw:
        if not isinstance(option, dict):
            _fail("invalid_option", key)
        value = option.get("value")
        if not isinstance(value, str) or not OPTION_VALUE_RE.match(value) or value in values:
            _fail("invalid_option", key)
        label = localized(option.get("label"), limit=OPTION_LABEL_MAX, key=key)
        if not label.get(default_language):
            _fail("option_label_required", key)
        values.add(value)
        out.append({"value": value, "label": label})
    return out


def _bounds(question: dict, raw: dict, key: str) -> None:
    low, high = _number_or_none(raw.get("min"), key), _number_or_none(raw.get("max"), key)
    if low is not None and high is not None and low > high:
        _fail("invalid_bounds", key)
    if question["type"] == "multiple_choice":
        count = len(question["options"])
        for bound in (low, high):
            if bound is not None and (not float(bound).is_integer() or not 0 <= bound <= count):
                _fail("invalid_bounds", key)
        low = int(low) if low is not None else None
        high = int(high) if high is not None else None
    question["min"], question["max"] = low, high


def _scale(question: dict, raw: dict, key: str, default_language: str) -> None:
    low = raw.get("scale_min", 1)
    high = raw.get("scale_max", 5)
    if low not in (0, 1) or isinstance(low, bool) or not isinstance(high, int) or isinstance(high, bool):
        _fail("invalid_scale", key)
    if not 2 <= high <= 10 or high <= low:
        _fail("invalid_scale", key)
    question["scale_min"], question["scale_max"] = low, high
    question["min_label"] = localized(raw.get("min_label"), limit=OPTION_LABEL_MAX, key=key)
    question["max_label"] = localized(raw.get("max_label"), limit=OPTION_LABEL_MAX, key=key)


def _base_question(raw: dict, ctx: Context) -> dict:
    key = raw.get("key")
    if not isinstance(key, str) or not KEY_RE.match(key):
        _fail("invalid_key", str(key or ""))
    if key in ctx.seen_keys:
        _fail("duplicate_key", key)
    kind = raw.get("type")
    if kind not in QUESTION_TYPES:
        _fail("invalid_type", key)
    if kind in MEDIA_TYPES and ctx.public:
        _fail("media_not_public", key)
    text = localized(raw.get("text"), limit=TEXT_MAX, key=key)
    if not text.get(ctx.default_language):
        _fail("question_text_required", key)
    return {
        "key": key,
        "type": kind,
        "text": text,
        "help": localized(raw.get("help"), limit=HELP_MAX, key=key),
        "required": raw.get("required") is True,
        # People write anything into a free text (an illness, a faith, a name), so its answers are always sensitive.
        "sensitive": kind in TEXT_TYPES or raw.get("sensitive") is True,
        "show_if": None,
        "options": [],
        "min": None,
        "max": None,
        "integer": False,
        "scale_min": 1,
        "scale_max": 5,
        "min_label": {},
        "max_label": {},
    }


def normalize_question(raw, ctx: Context) -> dict:
    if not isinstance(raw, dict):
        _fail("invalid_question")
    question = _base_question(raw, ctx)
    key, kind = question["key"], question["type"]
    if kind in OPTION_TYPES:
        question["options"] = _options(raw.get("options"), key, ctx.default_language)
    if kind in ("number", "multiple_choice"):
        _bounds(question, raw, key)
    if kind == "number":
        question["integer"] = raw.get("integer") is True
    if kind == "rating":
        _scale(question, raw, key, ctx.default_language)
    question["show_if"] = normalize_condition(raw.get("show_if"), ctx, key)
    ctx.seen_keys.add(key)
    ctx.earlier[key] = question
    return question


# ── conditions ──


def _condition_value(op: str, value, target: dict, key: str):
    """The value a simple condition compares with, checked against the referenced question."""
    kind = target["type"]
    if op in PRESENCE_OPS:
        return None
    option_values = {option["value"] for option in target["options"]}
    if op in ("in", "not_in"):
        if not isinstance(value, list) or not value or not all(isinstance(v, str) for v in value):
            _fail("invalid_condition", key)
        if option_values and not set(value) <= option_values:
            _fail("invalid_condition", key)
        return list(dict.fromkeys(value))
    if kind in OPTION_TYPES and op in ("equals", "not_equals", "contains"):
        if value not in option_values:
            _fail("invalid_condition", key)
        return value
    if kind == "yes_no":
        if not isinstance(value, bool):
            _fail("invalid_condition", key)
        return value
    if kind == "date":
        if not isinstance(value, str) or not DATE_RE.match(value):
            _fail("invalid_condition", key)
        return value
    if kind in TEXT_TYPES:
        if not isinstance(value, str) or not value.strip() or len(value) > 200:
            _fail("invalid_condition", key)
        return value.strip()
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        _fail("invalid_condition", key)
    return value


def _simple_condition(raw, ctx: Context, key: str) -> dict:
    if not isinstance(raw, dict):
        _fail("invalid_condition", key)
    target_key, op = raw.get("question"), raw.get("op")
    target = ctx.earlier.get(target_key) if isinstance(target_key, str) else None
    if target is None:
        # Only questions asked before this one: a rule never waits on a later answer.
        _fail("condition_order", key)
    if op not in OPS_BY_TYPE[target["type"]]:
        _fail("invalid_condition", key)
    condition = {"question": target_key, "op": op}
    if op not in PRESENCE_OPS:
        condition["value"] = _condition_value(op, raw.get("value"), target, key)
    return condition


def normalize_condition(raw, ctx: Context, key: str):
    if raw is None:
        return None
    if isinstance(raw, dict) and ("all" in raw or "any" in raw):
        group = "all" if "all" in raw else "any"
        items = raw.get(group)
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_CONDITIONS or len(raw) != 1:
            _fail("invalid_condition", key)
        return {group: [_simple_condition(item, ctx, key) for item in items]}
    return _simple_condition(raw, ctx, key)


# ── sections ──


def _section(raw, ctx: Context) -> dict:
    if not isinstance(raw, dict):
        _fail("invalid_section")
    key = raw.get("key")
    if not isinstance(key, str) or not KEY_RE.match(key):
        _fail("invalid_key", str(key or ""))
    if key in ctx.seen_keys:
        _fail("duplicate_key", key)
    # A section's rule looks at earlier sections only: its own questions are not asked yet.
    show_if = normalize_condition(raw.get("show_if"), ctx, key)
    ctx.seen_keys.add(key)
    questions = raw.get("questions") or []
    if not isinstance(questions, list) or len(questions) > MAX_QUESTIONS_PER_SECTION:
        _fail("too_many_questions", key)
    return {
        "key": key,
        "title": localized(raw.get("title"), limit=SECTION_TITLE_MAX, key=key),
        "description": localized(raw.get("description"), limit=TEXT_MAX, key=key),
        "show_if": show_if,
        "questions": [normalize_question(question, ctx) for question in questions],
    }


def normalize(raw, languages, default_language: str, *, public: bool = False) -> dict:
    """The canonical definition, or DefinitionError."""
    check_languages(languages, default_language)
    if not isinstance(raw, dict) or not isinstance(raw.get("sections"), list):
        _fail("invalid_definition")
    sections = raw["sections"]
    if not 1 <= len(sections) <= MAX_SECTIONS:
        _fail("invalid_definition")
    ctx = Context(default_language=default_language, public=public, seen_keys=set(), earlier={})
    normalized = {"sections": [_section(section, ctx) for section in sections]}
    if len(ctx.earlier) > MAX_QUESTIONS:
        _fail("too_many_questions")
    return normalized


# ── reading a stored definition ──


def questions_of(definition: dict) -> list[tuple[dict, dict]]:
    """(section, question) pairs in the order they are asked."""
    return [(section, question) for section in definition.get("sections", []) for question in section["questions"]]


def question_count(definition: dict) -> int:
    return len(questions_of(definition))


def has_media(definition: dict) -> bool:
    return any(question["type"] in MEDIA_TYPES for _, question in questions_of(definition))
