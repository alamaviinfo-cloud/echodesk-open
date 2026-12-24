"""Field values as plain JSON, comparable whether they came from the DB or memory.

A value read back from the database and the same value still in memory must
compare equal ("10" assigned to a DecimalField vs Decimal("10.0000") loaded),
otherwise every save would log phantom changes.
"""

import json
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from django.core.exceptions import ValidationError
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models
from django.db.models.fields.files import FieldFile

from apps.history.registry import ALWAYS_IGNORED


def tracked_fields(model) -> list:
    """Concrete fields whose changes are history (not the pk, not auto timestamps)."""
    return [
        f
        for f in model._meta.concrete_fields
        if not f.primary_key and f.name not in ALWAYS_IGNORED and not getattr(f, "auto_now", False)
    ]


def to_json(field, raw):
    if raw is None:
        return None
    if isinstance(field, models.FileField):
        return raw.name if isinstance(raw, FieldFile) else str(raw)
    if field.is_relation:
        return str(raw)
    try:
        value = field.to_python(raw)
    except ValidationError:
        value = raw
    return _plain(field, value)


def _plain(field, value):
    if value is None:
        return None
    if isinstance(value, Decimal):
        places = getattr(field, "decimal_places", None)
        return str(value.quantize(Decimal(1).scaleb(-places)) if places is not None else value)
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat() if value.tzinfo else value.isoformat()
    if isinstance(value, date | time):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, dict | list | tuple):
        return json.loads(json.dumps(value, cls=DjangoJSONEncoder))
    return value


def from_json(field, value):
    """The Python value to assign back to `field.attname` when undoing."""
    if value is None:
        return None
    if isinstance(field, models.FileField):
        return value
    if field.is_relation:
        return field.target_field.to_python(value)
    return field.to_python(value)


def instance_values(instance, only: set[str] | None = None) -> dict:
    """Values as they are in memory, skipping deferred fields (reading one would query)."""
    deferred = instance.get_deferred_fields()
    values = {}
    for f in tracked_fields(type(instance)):
        if f.attname in deferred or (only is not None and f.name not in only):
            continue
        values[f.name] = to_json(f, getattr(instance, f.attname))
    return values


def row_values(model, pk) -> dict | None:
    """Values as they are in the database right now (None if the row is gone)."""
    fields = tracked_fields(model)
    row = model._base_manager.filter(pk=pk).values(*[f.attname for f in fields]).first()
    if row is None:
        return None
    return {f.name: to_json(f, row[f.attname]) for f in fields}
