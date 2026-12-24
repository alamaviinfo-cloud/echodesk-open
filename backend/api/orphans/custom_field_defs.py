"""The organization's orphan field definitions: list, define, change, retire, delete (sync services).

Read by the programme team (`orphans.program`) or `orphans.settings`; changed with `orphans.settings`. The key is made
from the label when not given and never changes; a field with values is retired, never deleted.
"""

import re
import unicodedata

from django.db import IntegrityError, transaction
from django.utils import timezone
from fastapi import HTTPException

from apps.orphans import custom_fields as cf
from apps.orphans.models import OrphanCustomField

from . import import_fields

# Import column keys and the file's own field names a custom key must not shadow.
RESERVED = frozenset(import_fields.FIELD_KEYS) | {"external_id", "custom", "household_custom", "id", "status"}
_TR = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c"})


def _refuse(code: str, status: int = 400):
    raise HTTPException(status_code=status, detail=code)


def slug(label: str) -> str:
    text = unicodedata.normalize("NFKD", label.translate(_TR).lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[^a-z0-9]+", "_", text).strip("_")
    text = re.sub(r"_+", "_", text)
    if not text or not text[0].isalpha():
        text = f"alan_{text}".strip("_")
    return text[:40].rstrip("_")


def out(definition: OrphanCustomField, *, counts: bool = False) -> dict:
    data = {
        "id": definition.id,
        "key": definition.key,
        "column": cf.book_field(definition),
        "label": definition.label,
        "target": definition.target,
        "field_type": definition.field_type,
        "options": definition.options or [],
        "required": definition.required,
        "sensitive": definition.sensitive,
        "sort_order": definition.sort_order,
        "section": definition.section,
        "help_text": definition.help_text,
        "retired": definition.retired_at is not None,
        "retired_at": definition.retired_at,
    }
    if counts:
        data["value_count"] = cf.value_count(definition)
    return data


def list_sync(charity, *, include_retired: bool = True, counts: bool = False) -> list[dict]:
    rows = cf.definitions(charity.id, active_only=not include_retired)
    return [out(d, counts=counts) for d in rows]


def _options(kind: str, options) -> list[str]:
    if kind not in (cf.T.SELECT, cf.T.MULTI_SELECT):
        return []
    cleaned = list(dict.fromkeys(str(o).strip()[: cf.OPTION_MAX] for o in (options or []) if str(o).strip()))
    if not cleaned:
        _refuse("error.orphans.custom_field_options_required")
    # A multi-select value arrives as text split on these (import cells, the list filter).
    if kind == cf.T.MULTI_SELECT and any(mark in option for option in cleaned for mark in ",;\n"):
        _refuse("error.orphans.custom_field_invalid_option")
    if len(cleaned) > cf.MAX_OPTIONS:
        _refuse("error.orphans.custom_field_too_many_options")
    return cleaned


def _key(data: dict) -> str:
    key = (data.get("key") or "").strip().lower() or slug(data["label"])
    if not cf.KEY_PATTERN.match(key) or "__" in key:
        _refuse("error.orphans.custom_field_invalid_key")
    if key in RESERVED:
        _refuse("error.orphans.custom_field_key_reserved")
    return key


def create_sync(charity, user, data: dict) -> dict:
    label = (data.get("label") or "").strip()
    if not label:
        _refuse("error.orphans.custom_field_label_required")
    data = {**data, "label": label}
    key = _key(data)
    kind = data.get("field_type") or cf.T.TEXT
    with transaction.atomic():
        existing = OrphanCustomField.objects.select_for_update().filter(charity=charity)
        if existing.count() >= cf.MAX_FIELDS:
            _refuse("error.orphans.custom_field_limit", 409)
        if existing.filter(key=key).exists():
            _refuse("error.orphans.custom_field_key_exists", 409)
        target = data.get("target") or cf.FILE
        order = data.get("sort_order")
        if order is None:
            order = existing.filter(target=target).count()
        try:
            definition = OrphanCustomField.objects.create(
                charity=charity,
                target=target,
                key=key,
                label=label[:120],
                field_type=kind,
                options=_options(kind, data.get("options")),
                required=bool(data.get("required")),
                sensitive=bool(data.get("sensitive")),
                sort_order=order,
                section=(data.get("section") or "").strip()[:60],
                help_text=(data.get("help_text") or "").strip()[:300],
                created_by=user,
            )
        except IntegrityError:
            _refuse("error.orphans.custom_field_key_exists", 409)
    return out(definition)


def _get(charity, field_id, *, lock: bool = False) -> OrphanCustomField:
    qs = OrphanCustomField.objects.filter(charity=charity)
    if lock:
        qs = qs.select_for_update()
    found = qs.filter(id=field_id).first()
    if found is None:
        _refuse("error.orphans.custom_field_not_found", 404)
    return found


def update_sync(charity, data: dict, field_id, *, sees_identity: bool = False) -> dict:
    """Rename, reorder, move to another section, change options, required, sensitive, retire or bring back. The key
    and the target never change; the type only while no value is stored. Making a sensitive field ordinary shows its
    values to everyone on the file, so only an identity holder may."""
    with transaction.atomic():
        definition = _get(charity, field_id, lock=True)
        if data.get("sensitive") is False and definition.sensitive and not sees_identity:
            _refuse("error.orphans.identity_forbidden", 403)
        if "label" in data and data["label"] is not None:
            label = data["label"].strip()
            if not label:
                _refuse("error.orphans.custom_field_label_required")
            definition.label = label[:120]
        kind = data.get("field_type") or definition.field_type
        if kind != definition.field_type:
            if cf.has_values(definition):
                _refuse("error.orphans.custom_field_in_use", 409)
            definition.field_type = kind
            definition.options = _options(kind, data.get("options", definition.options))
        elif data.get("options") is not None:
            definition.options = _options(kind, data["options"])
        for name in ("required", "sensitive"):
            if data.get(name) is not None:
                setattr(definition, name, bool(data[name]))
        if data.get("sort_order") is not None:
            definition.sort_order = data["sort_order"]
        for name, size in (("section", 60), ("help_text", 300)):
            if data.get(name) is not None:
                setattr(definition, name, data[name].strip()[:size])
        if data.get("retired") is not None:
            definition.retired_at = (definition.retired_at or timezone.now()) if data["retired"] else None
        definition.save()
    return out(definition, counts=True)


def reorder_sync(charity, ids: list) -> list[dict]:
    with transaction.atomic():
        rows = {d.id: d for d in OrphanCustomField.objects.select_for_update().filter(charity=charity)}
        if any(i not in rows for i in ids):
            _refuse("error.orphans.custom_field_not_found", 404)
        for order, field_id in enumerate(ids):
            definition = rows[field_id]
            if definition.sort_order != order:
                definition.sort_order = order
                definition.save(update_fields=["sort_order", "updated_at"])
    return list_sync(charity, counts=True)


def delete_sync(charity, field_id) -> None:
    """Only a field no record holds a value of (a typo, a field made by mistake); otherwise retire it."""
    with transaction.atomic():
        definition = _get(charity, field_id, lock=True)
        if cf.has_values(definition):
            _refuse("error.orphans.custom_field_in_use", 409)
        definition.delete()
