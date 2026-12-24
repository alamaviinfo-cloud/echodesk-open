"""Application form texts in the applicant's language (en / tr / ar).

A form is written in one language (`ApplicationForm.language`); `translations` holds the other two, for the form
(`title`, `intro`, `thank_you_text`, `consent_text`) and for each question (`label`, `help_text`, `options`: labels in
the order of the question's options). A missing language or text falls back to English, then to the form's own text.
Only labels change: an answer is always one of the canonical `options`.
"""

LANGUAGES = ("en", "tr", "ar")
FALLBACK = "en"
FORM_TEXTS = ("title", "intro", "thank_you_text", "consent_text")
FIELD_TEXTS = ("label", "help_text")


def _entry(translations, lang: str) -> dict:
    entry = translations.get(lang) if isinstance(translations, dict) else None
    return entry if isinstance(entry, dict) else {}


def _text(translations, lang: str, key: str) -> str:
    value = _entry(translations, lang).get(key)
    return value if isinstance(value, str) and value.strip() else ""


def has_language(translations, lang: str) -> bool:
    """The form has its own text in `lang` (a translated title), not only a fallback."""
    return bool(_text(translations, lang, "title"))


def pick(translations, lang: str, key: str, base: str, base_lang: str) -> str:
    """The text `key` in `lang`: its translation, else the English one, else the form's own text."""
    if lang != base_lang:
        own = _text(translations, lang, key)
        if own:
            return own
        if base_lang != FALLBACK:
            english = _text(translations, FALLBACK, key)
            if english:
                return english
    return base or ""


def option_labels(translations, lang: str, options: list, base_lang: str) -> list[str]:
    """What the applicant reads for each option, in the options' order. Fixed choices of standard fields (codes such
    as `female`) carry labels in every language, the form's own included."""
    for candidate in dict.fromkeys((lang, base_lang if lang == base_lang else FALLBACK, base_lang)):
        labels = _entry(translations, candidate).get("options")
        if (
            isinstance(labels, list)
            and len(labels) == len(options)
            and all(isinstance(label, str) and label.strip() for label in labels)
        ):
            return [label.strip() for label in labels]
    return [str(option) for option in options]
