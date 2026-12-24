"""Template text: `{placeholder}`s, validation of what staff write, and filling at send time."""

import re
from collections.abc import Iterable, Mapping

from apps.autonotify.contracts import Placeholder

PLACEHOLDER = re.compile(r"\{([a-z][a-z0-9_]{0,39})\}")
_ANY_BRACE = re.compile(r"[{}]")
# Something that reads as an HTML tag or entity: staff text is plain text, the mail template does the markup.
_HTML = re.compile(r"<\s*/?\s*[a-zA-Z!]|&(#\d+|#x[0-9a-fA-F]+|[a-zA-Z]+);")
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")

SUBJECT_MAX = 200
BODY_MAX = 5000

# Filled by the engine for every rule.
COMMON_PLACEHOLDERS = (
    Placeholder(
        "organization",
        "autonotify.placeholders.organization",
        {"tr": "Örnek Vakıf", "en": "Example Foundation", "ar": "مؤسسة نموذجية"},
    ),
    Placeholder("first_name", "autonotify.placeholders.first_name", {"tr": "Ayşe", "en": "Alex", "ar": "سارة"}),
    Placeholder(
        "full_name", "autonotify.placeholders.full_name", {"tr": "Ayşe Yılmaz", "en": "Alex Morgan", "ar": "سارة أحمد"}
    ),
)


class TextError(ValueError):
    """A staff-written text the engine refuses; `code` is the API error code."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def used_placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text or ""))


def check(text: str, allowed: Iterable[str], *, limit: int, single_line: bool = False, required: bool = True) -> str:
    """The text as stored (trimmed, line endings unified) or TextError."""
    text = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        if required:
            raise TextError("error.autonotify.text_required")
        return ""
    if len(text) > limit:
        raise TextError("error.autonotify.text_too_long")
    if _CONTROL.search(text) or (single_line and "\n" in text):
        raise TextError("error.autonotify.invalid_text")
    if _HTML.search(text):
        raise TextError("error.autonotify.html_not_allowed")
    if used_placeholders(text) - set(allowed):
        raise TextError("error.autonotify.unknown_placeholder")
    if _ANY_BRACE.search(PLACEHOLDER.sub("", text)):
        raise TextError("error.autonotify.invalid_placeholder")
    return text


def _clean_value(value) -> str:
    return _CONTROL.sub(" ", str(value if value is not None else ""))


def fill(text: str, values: Mapping[str, str], *, single_line: bool = False) -> str:
    """Put the values in; a placeholder without a value becomes empty."""
    filled = PLACEHOLDER.sub(lambda match: _clean_value(values.get(match.group(1), "")), text or "")
    return " ".join(filled.split()) if single_line else filled.strip()


def paragraphs(text: str) -> list[str]:
    return [block.strip() for block in re.split(r"\n\s*\n", text or "") if block.strip()]


def sample_of(placeholder: Placeholder, locale: str) -> str:
    sample = placeholder.sample
    if isinstance(sample, Mapping):
        return sample.get(locale) or sample.get("en") or sample.get("tr") or ""
    return sample or ""


def first_name(full_name: str) -> str:
    parts = (full_name or "").split()
    return parts[0] if parts else ""
