"""Shared Pydantic bases and Django update helpers for PATCH/PUT endpoints."""

from typing import ClassVar

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator
from pydantic_core import InitErrorDetails, PydanticCustomError


class UpdateIn(BaseModel):
    """Base for update/patch payloads.

    - Unknown keys fail with 422 (`extra="forbid"`).
    - `None` explicitly clears nullable columns.
    - `None` on a `blank=True, null=False` text/collection field coerces to `""` / `[]` / `{}`.
    - `None` on a non-nullable / required field fails with 422 naming the field (never 500).
    """

    model_config = ConfigDict(extra="forbid")

    _non_null_fields: ClassVar[frozenset[str]] = frozenset()
    _null_to_empty_fields: ClassVar[frozenset[str]] = frozenset()
    _null_to_list_fields: ClassVar[frozenset[str]] = frozenset()
    _null_to_dict_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="after")
    def _enforce_nullability(self):
        errors: list[InitErrorDetails] = []
        for field in self.model_fields_set:
            if getattr(self, field) is not None:
                continue
            if field in self._non_null_fields:
                errors.append(
                    InitErrorDetails(
                        type=PydanticCustomError("value_error", "Field cannot be null"),
                        loc=(field,),
                        input=None,
                    )
                )
            elif field in self._null_to_empty_fields:
                object.__setattr__(self, field, "")
            elif field in self._null_to_list_fields:
                object.__setattr__(self, field, [])
            elif field in self._null_to_dict_fields:
                object.__setattr__(self, field, {})
        if errors:
            raise ValidationError.from_exception_data(self.__class__.__name__, errors)
        return self


def model_update_fields(model, keys) -> list[str]:
    """Map payload keys (including FK attnames like `section_id`) to Django field names plus `updated_at`.

    `apps/history/values.py` filters `update_fields` by `field.name`, so passing an attname directly
    would save the column in Django while silently omitting the FK change from `ChangeLog`.
    """
    names: list[str] = []
    seen: set[str] = set()
    for key in keys:
        name = model._meta.get_field(key).name
        if name not in seen:
            seen.add(name)
            names.append(name)
    if "updated_at" not in seen:
        names.append("updated_at")
    return names
