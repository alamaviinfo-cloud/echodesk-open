"""Generic pieces for the sweeps in `tests/test_tenant_isolation.py`.

- `api_routes()` lists every operation of the app, also those of included routers.
- `discover_id_fields()` lists the id-shaped fields of each write route's body, form and query (also nested ones).
- `ModelFactory` creates a minimal row of any model for an organization, with the parents it needs in the same
  organization (rows already made are reused, so a path's `goal` belongs to the path's `orphan`).
- `build_body()` fills a pydantic body with plausible values for its required fields.
"""

from __future__ import annotations

import datetime as dt
import enum
import itertools
import re
import types
import typing
import uuid
from decimal import Decimal

from django.db import models
from fastapi.routing import APIRoute, RouteContext, iter_route_contexts
from pydantic import BaseModel

ID_FIELD = re.compile(r"(^|_)ids?$")
WRITES = {"POST", "PUT", "PATCH", "DELETE"}
_seq = itertools.count(1)


# ── Routes ───────────────────────────────────────────────────────────────────


def api_routes(app) -> list[RouteContext]:
    """Every API route with its full path. `app.routes` alone holds one opaque entry per included router, so a plain
    loop over it would find nothing and a sweep built on it would pass without checking anything."""
    return [route for route in iter_route_contexts(app.routes) if isinstance(route.original_route, APIRoute)]


def operations(app) -> list[tuple[str, str]]:
    return [(method, route.path) for route in api_routes(app) for method in sorted(route.methods - {"HEAD", "OPTIONS"})]


def find_route(app, method: str, path: str) -> RouteContext:
    for route in api_routes(app):
        if route.path == path and method in route.methods:
            return route
    raise LookupError(f"{method} {path}")


def path_params(path: str) -> list[str]:
    return [name for name in re.findall(r"{(\w+)}", path) if name != "charity_id"]


def _strip_optional(annotation):
    args = typing.get_args(annotation)
    if typing.get_origin(annotation) in (typing.Union, types.UnionType):
        non_null = [a for a in args if a is not type(None)]
        if len(non_null) == 1:
            return non_null[0]
    if typing.get_origin(annotation) is typing.Annotated:
        return args[0]
    return annotation


def _model_types(annotation) -> list[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return [annotation]
    return [found for arg in typing.get_args(annotation) for found in _model_types(arg)]


def _id_fields(model: type[BaseModel], prefix: str = "", seen=frozenset()) -> list[str]:
    seen = seen | {model}
    names = []
    for name, field in model.model_fields.items():
        if ID_FIELD.search(name):
            names.append(prefix + name)
        for nested in _model_types(field.annotation):
            if nested not in seen:
                names += _id_fields(nested, f"{prefix}{name}.", seen)
    return names


def body_model(route) -> type[BaseModel] | None:
    params = route.dependant.body_params
    if len(params) != 1:
        return None
    found = _model_types(params[0].field_info.annotation)
    return found[0] if found else None


def is_form(route) -> bool:
    return bool(route.dependant.body_params) and body_model(route) is None


def file_fields(route) -> list[str]:
    return [p.name for p in route.dependant.body_params if "UploadFile" in repr(p.field_info.annotation)]


def discover_id_fields(app, prefixes) -> list[tuple[str, str, str, str]]:
    """[(method, path, field, where)] of the write routes; `where` is "body", "form" or "query"."""
    cases = []
    for route in api_routes(app):
        if not route.path.startswith(prefixes):
            continue
        for method in sorted(route.methods & WRITES):
            model = body_model(route)
            if model is not None:
                cases += [(method, route.path, name, "body") for name in dict.fromkeys(_id_fields(model))]
            elif is_form(route):
                names = [p.name for p in route.dependant.body_params if ID_FIELD.search(p.name)]
                cases += [(method, route.path, name, "form") for name in names]
            names = [p.name for p in route.dependant.query_params if ID_FIELD.search(p.name)]
            cases += [(method, route.path, name, "query") for name in names]
    return cases


# ── Rows ─────────────────────────────────────────────────────────────────────


def snapshot(obj) -> dict | None:
    """Column values of a row as stored now (None once it is gone)."""
    fresh = type(obj).objects.filter(pk=obj.pk).first()
    if fresh is None:
        return None
    return {field.attname: getattr(fresh, field.attname) for field in fresh._meta.concrete_fields}


def json_id(pk):
    return str(pk) if isinstance(pk, uuid.UUID) else pk


_SKIP = object()


class ModelFactory:
    """Minimal rows for one organization; `made` remembers one row per model so children link to it."""

    def __init__(self, charity, make_user, defaults: dict[str, dict] | None = None, *, mark: str = "OWN"):
        self.charity = charity
        self.make_user = make_user
        self.mark = mark  # every text of these rows starts with it, so an answer that shows one is recognised
        # Model label → field values a plain row would not get right (a state that lets the route run); a callable gets
        # this factory.
        self.defaults = defaults or {}
        self.made: dict[type[models.Model], models.Model] = {}

    def get(self, model):
        return self.made[model] if model in self.made else self.make(model)

    def make(self, model, *, remember=True, **values):
        from apps.accounts.models import User
        from apps.tenants.models import Charity, Membership

        if model is Charity:
            return self.charity
        if model in (User, Membership) and not values:
            # An owner, so that a refusal is never about what the person may do in their own organization.
            membership = Membership.objects.create(user=self.make_user(), charity=self.charity, is_owner=True)
            row = membership.user if model is User else membership
        else:
            own = self.defaults.get(model._meta.label, {})
            values = {**{name: value(self) if callable(value) else value for name, value in own.items()}, **values}
            for field in model._meta.concrete_fields:
                if field.name in values or field.attname in values:
                    continue
                if field.primary_key and (field.has_default() or isinstance(field, models.AutoField)):
                    continue
                value = self._value_for(model, field)
                if value is not _SKIP:
                    values[field.name] = value
            row = model.objects.create(**values)
        if remember:
            self.made.setdefault(model, row)
        return row

    def _value_for(self, model, field):
        from apps.tenants.models import Charity

        if field.is_relation:
            related = field.related_model
            if related is Charity:
                return self.charity
            if related is model:
                return _SKIP
            if related in self.made:
                return self.made[related]
            return _SKIP if field.null else self.get(related)
        if field.has_default() or field.null:
            return _SKIP
        if field.choices:
            return field.choices[0][0]
        number = next(_seq)
        if isinstance(field, models.EmailField):
            return f"{self.mark}{number}@example.org".lower()
        if isinstance(field, (models.CharField, models.TextField)):
            return f"{self.mark}{number}"[: field.max_length or 40]
        if isinstance(field, models.DateTimeField):
            return dt.datetime.now(dt.UTC) + dt.timedelta(days=1)
        if isinstance(field, models.TimeField):
            return dt.time(9, 0)
        if isinstance(field, models.DateField):
            return dt.date.today()
        if isinstance(field, models.DecimalField):
            return Decimal("1")
        if isinstance(field, (models.IntegerField, models.FloatField)):
            return number % 4 + 1  # small enough for a score, a weekday or a level
        if isinstance(field, models.BooleanField):
            return False
        if isinstance(field, models.JSONField):
            return {}
        if isinstance(field, models.UUIDField):
            return uuid.uuid4()
        return _SKIP


# ── Request bodies ───────────────────────────────────────────────────────────


def _first_literal(annotation):
    for arg in (*typing.get_args(annotation), annotation):
        if typing.get_origin(arg) is typing.Literal:
            return typing.get_args(arg)[0]
        if isinstance(arg, type) and issubclass(arg, enum.Enum):
            return next(iter(arg)).value
    return None


def _bound(field, name):
    return next((value for meta in field.metadata if (value := getattr(meta, name, None)) is not None), None)


def _scalar(annotation, name, field, *, item=False):
    """`item`: one element of a list field, whose own length bounds count elements, not characters."""
    number = next(_seq)
    if annotation is bool:
        return False
    if annotation is int:
        return max(1, int(_bound(field, "ge") or _bound(field, "gt") or 0))
    if annotation in (float, Decimal):
        return "10"
    if annotation is dt.date:
        return dt.date.today().isoformat()
    if annotation is dt.datetime:
        return dt.datetime.now(dt.UTC).isoformat()
    if annotation is dt.time:
        return "10:00"
    if annotation is uuid.UUID:
        return str(uuid.uuid4())
    if "email" in name:
        return f"sweep{number}@example.org"
    if "phone" in name:
        return "+90 555 000 00 01"
    text = f"SWEEP{number}"
    if item:
        return text
    return text.ljust(_bound(field, "min_length") or 0, "0")[: _bound(field, "max_length")]


def sample_value(name: str, field, resolve_id):
    """A plausible value for a required field; ids come from `resolve_id(name)`."""
    annotation = _strip_optional(field.annotation)
    if ID_FIELD.search(name):
        value = resolve_id(name)
        return [value] if name.endswith("ids") else value
    if (literal := _first_literal(annotation)) is not None:
        return literal
    nested = _model_types(annotation)
    if typing.get_origin(annotation) in (list, set, tuple):
        if not _bound(field, "min_length"):
            return []
        inner = (typing.get_args(annotation) or (str,))[0]
        return [build_body(nested[0], resolve_id) if nested else _scalar(inner, name, field, item=True)]
    if nested:
        return build_body(nested[0], resolve_id)
    if annotation is dict or typing.get_origin(annotation) is dict:
        return {}
    return _scalar(annotation, name, field)


def build_body(model: type[BaseModel], resolve_id) -> dict:
    return {
        field.alias or name: sample_value(name, field, resolve_id)
        for name, field in model.model_fields.items()
        if field.is_required()
    }


def set_field(body: dict, model: type[BaseModel], dotted: str, value, resolve_id) -> None:
    """Put `value` at `a.b` in `body`, creating the required siblings of nested objects and lists on the way."""
    head, _, rest = dotted.partition(".")
    if not rest:
        body[head] = [value] if head.endswith("ids") else value
        return
    annotation = _strip_optional(model.model_fields[head].annotation)
    nested = _model_types(annotation)[0]
    in_list = typing.get_origin(annotation) in (list, set, tuple)
    child = body.get(head) or build_body(nested, resolve_id)
    children = child if isinstance(child, list) else [child]
    set_field(children[0], nested, rest, value, resolve_id)
    body[head] = children if in_list else children[0]
