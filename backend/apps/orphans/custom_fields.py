"""The organization's own orphan fields (`OrphanCustomField`) and their values.

Every organization keeps its lists differently, so each defines its own fields for the orphan
file (`OrphanFile.custom_values`) and the household (`OrphanHouseholdValues.values`). This module is the one place a
value is checked and written; the file screen, the table import and the export all call it.

- A value is checked against its definition (`clean`): text ≤ 500, long text ≤ 5000, a number, an ISO date, one of
  the options, a subset of the options, yes/no. An empty value (None, "", []) removes the value.
- Writing to a retired or unknown key is refused; a sensitive field needs `orphans.identity` (403 like the identity
  fields) and its change is kept in the book as "changed" only (`hidden`).
- Book entries: `custom.<key>` for the file, `household_custom.<key>` (with `household_id`) for the household; the
  update import's rollback puts the `before` values back from them.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db.models import Q

from .models import OrphanCustomField, OrphanFile, OrphanHouseholdValues

FILE, HOUSEHOLD = OrphanCustomField.Target.FILE, OrphanCustomField.Target.HOUSEHOLD
T = OrphanCustomField.Type
FILE_PREFIX, HOUSEHOLD_PREFIX = "custom.", "household_custom."
# Lower-case ASCII, starting with a letter; no double underscore (the key goes into a JSON key lookup).
KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
MAX_FIELDS = 100
MAX_OPTIONS = 100
TEXT_MAX = {T.TEXT: 500, T.LONG_TEXT: 5000}
OPTION_MAX = 120
# The book fields the update import's rollback knows (`api.orphans.importing._restore_updates`).
BOOK_PREFIXES = (FILE_PREFIX, HOUSEHOLD_PREFIX)
_TRUE = {"true", "1", "evet", "e", "yes", "y", "var", "x", "✓", "نعم"}
_FALSE = {"false", "0", "hayır", "hayir", "h", "no", "n", "yok", "لا"}


class CustomValueError(ValueError):
    """A value its definition refuses: `code` is the row or field error code (`invalid_number`, `invalid_choice`…)."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def definitions(charity_id, *, target: str | None = None, active_only: bool = True) -> list[OrphanCustomField]:
    qs = OrphanCustomField.objects.filter(charity_id=charity_id)
    if target:
        qs = qs.filter(target=target)
    if active_only:
        qs = qs.filter(retired_at__isnull=True)
    return list(qs.order_by("target", "sort_order", "label"))


def by_key(charity_id, *, active_only: bool = False) -> dict[str, OrphanCustomField]:
    return {d.key: d for d in definitions(charity_id, active_only=active_only)}


def book_field(definition: OrphanCustomField) -> str:
    return f"{HOUSEHOLD_PREFIX if definition.target == HOUSEHOLD else FILE_PREFIX}{definition.key}"


# ── values ──


def _number(raw):
    if isinstance(raw, bool):
        raise CustomValueError("invalid_number")
    if isinstance(raw, int | float):
        number = Decimal(str(raw))
    else:
        text = str(raw).strip().replace(" ", "")
        if "," in text and "." not in text:
            text = text.replace(",", ".")  # "12,5" as Turkish spreadsheets write it
        try:
            number = Decimal(text)
        except InvalidOperation:
            raise CustomValueError("invalid_number") from None
    if not number.is_finite() or abs(number) >= Decimal("1e12"):
        raise CustomValueError("invalid_number")
    return int(number) if number == number.to_integral_value() else float(number)


def _date(raw) -> str:
    if isinstance(raw, date):
        return raw.isoformat()
    from api.table_import.values import parse_date

    try:
        parsed = parse_date(str(raw).strip(), today=date.today())
    except ValueError:
        raise CustomValueError("invalid_date") from None
    if parsed is None:
        raise CustomValueError("invalid_date")
    return parsed.isoformat()


def _yes_no(raw) -> bool:
    if isinstance(raw, bool):
        return raw
    text = str(raw).strip().lower()
    if text in _TRUE:
        return True
    if text in _FALSE:
        return False
    raise CustomValueError("invalid_bool")


def _option(definition: OrphanCustomField, raw) -> str:
    """The option as defined, matched without case and spaces around it."""
    text = str(raw).strip()
    for option in definition.options or []:
        if option.casefold() == text.casefold():
            return option
    raise CustomValueError("invalid_choice")


def is_empty(value) -> bool:
    return value is None or value == "" or value == []


def clean(definition: OrphanCustomField, raw):
    """The stored value for `raw`, or None for an empty one. Raises `CustomValueError`."""
    if isinstance(raw, str):
        raw = raw.strip()
    if is_empty(raw):
        return None
    kind = definition.field_type
    if kind in TEXT_MAX:
        if isinstance(raw, dict | list):
            raise CustomValueError("invalid_text")
        text = str(raw).strip()
        if len(text) > TEXT_MAX[kind]:
            raise CustomValueError("too_long")
        return text
    if kind == T.NUMBER:
        return _number(raw)
    if kind == T.DATE:
        return _date(raw)
    if kind == T.YES_NO:
        return _yes_no(raw)
    if kind == T.SELECT:
        return _option(definition, raw)
    if kind == T.MULTI_SELECT:
        items = raw if isinstance(raw, list) else re.split(r"[;,\n]", str(raw))
        chosen = [_option(definition, item) for item in items if str(item).strip()]
        ordered = [option for option in definition.options if option in chosen]
        return ordered or None
    raise CustomValueError("invalid_value")


def display(definition: OrphanCustomField, value) -> str:
    """A value as text (export): yes/no in words, a list joined."""
    if is_empty(value):
        return ""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value)
    return str(value)


# ── reading ──


def household_values(household_id) -> dict:
    row = OrphanHouseholdValues.objects.filter(household_id=household_id).values_list("values", flat=True).first()
    return dict(row or {})


def values_out(orphan: OrphanFile, *, sensitive: bool) -> dict:
    """{"file": {key: value}, "household": {key: value}} of the active fields; the sensitive ones only when
    `sensitive` (the identity route), the others only when not."""
    out = {"file": {}, "household": {}}
    household = household_values(orphan.household_id)
    for definition in definitions(orphan.charity_id):
        if definition.sensitive != sensitive:
            continue
        store = household if definition.target == HOUSEHOLD else (orphan.custom_values or {})
        if definition.key in store:
            out[definition.target][definition.key] = store[definition.key]
    return out


def missing_required(orphan: OrphanFile) -> list[str]:
    """Keys of active required non-sensitive fields without a value (the file screen marks them)."""
    household = household_values(orphan.household_id)
    missing = []
    for definition in definitions(orphan.charity_id):
        if not definition.required or definition.sensitive:
            continue
        store = household if definition.target == HOUSEHOLD else (orphan.custom_values or {})
        if is_empty(store.get(definition.key)):
            missing.append(definition.key)
    return missing


# ── writing ──


class Refused(Exception):
    def __init__(self, code: str, status: int = 400, field: str = ""):
        super().__init__(code)
        self.code, self.status, self.field = code, status, field


def checked(charity_id, target: str, data: dict, *, sees_identity: bool) -> dict:
    """{key: cleaned value or None} for `data`, every key an active field of `target`. Raises `Refused`."""
    known = {d.key: d for d in definitions(charity_id, target=target, active_only=False)}
    out = {}
    for key, raw in (data or {}).items():
        definition = known.get(key)
        if definition is None:
            raise Refused("error.orphans.custom_field_unknown", 400, key)
        if definition.retired_at is not None:
            raise Refused("error.orphans.custom_field_retired", 400, key)
        if definition.sensitive and not sees_identity:
            raise Refused("error.orphans.identity_forbidden", 403, key)
        try:
            out[key] = clean(definition, raw)
        except CustomValueError as problem:
            raise Refused(f"error.orphans.custom_{problem.code}", 400, key) from None
        if out[key] is None and definition.required:
            raise Refused("error.orphans.custom_field_required", 400, key)
    return out


def _apply(store: dict, values: dict, known: dict, prefix: str, extra: dict) -> list[dict]:
    changes = []
    for key, value in values.items():
        before = store.get(key)
        if before == value or (value is None and key not in store):
            continue
        if value is None:
            store.pop(key, None)
        else:
            store[key] = value
        entry = {"field": f"{prefix}{key}", **extra}
        if known[key].sensitive:
            entry["hidden"] = True
        else:
            entry.update({"before": before, "after": value})
        changes.append(entry)
    return changes


def apply_file(orphan: OrphanFile, values: dict) -> list[dict]:
    """Set checked values on the file (the caller saves it); the book entries."""
    known = by_key(orphan.charity_id)
    store = dict(orphan.custom_values or {})
    changes = _apply(store, values, known, FILE_PREFIX, {})
    orphan.custom_values = store
    return changes


def locked_household_row(charity_id, household_id) -> OrphanHouseholdValues:
    """The household's values row, made if missing and locked (two writers of one household wait for each other)."""
    OrphanHouseholdValues.objects.get_or_create(household_id=household_id, defaults={"charity_id": charity_id})
    return OrphanHouseholdValues.objects.select_for_update().get(household_id=household_id, charity_id=charity_id)


def apply_household(charity_id, household_id, values: dict, *, only_empty: bool = False) -> list[dict]:
    """Write checked household values under the row's lock; `only_empty` fills only keys without a value (a new
    file joining an existing household never overwrites what is there)."""
    if not values:
        return []
    known = by_key(charity_id)
    row = locked_household_row(charity_id, household_id)
    store = dict(row.values or {})
    if only_empty:
        values = {k: v for k, v in values.items() if is_empty(store.get(k))}
    changes = _apply(store, values, known, HOUSEHOLD_PREFIX, {"household_id": str(household_id)})
    if changes:
        row.values = store
        row.save()
    return changes


def has_values(definition: OrphanCustomField) -> bool:
    if definition.target == HOUSEHOLD:
        qs = OrphanHouseholdValues.objects.filter(charity_id=definition.charity_id)
        return qs.filter(Q(values__has_key=definition.key)).exists()
    return OrphanFile.objects.filter(charity_id=definition.charity_id, custom_values__has_key=definition.key).exists()


def value_count(definition: OrphanCustomField) -> int:
    if definition.target == HOUSEHOLD:
        return OrphanHouseholdValues.objects.filter(
            charity_id=definition.charity_id, values__has_key=definition.key
        ).count()
    return OrphanFile.objects.filter(charity_id=definition.charity_id, custom_values__has_key=definition.key).count()
