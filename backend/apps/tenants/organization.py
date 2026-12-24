"""Values stored on the Charity (locale, time zone, brand color, module choices), validated the same way by the model
and the API schemas."""

import re
from functools import cache

from django.core.exceptions import ValidationError

LOCALES: tuple[str, ...] = ("en", "tr")
DEFAULT_TIMEZONE = "UTC"

_HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def is_hex_color(value: str) -> bool:
    return bool(_HEX_COLOR.match(value or ""))


def validate_primary_color(value: str) -> None:
    """Blank (no own color) or `#RRGGBB`."""
    if value and not is_hex_color(value):
        raise ValidationError("error.tenants.invalid_color", code="invalid_color")


def validate_module_choices(value) -> None:
    """A dict of module key → bool, known modules only."""
    from apps.modules.catalog import MODULE_KEYS

    if (
        not isinstance(value, dict)
        or not all(isinstance(v, bool) for v in value.values())
        or not set(value) <= set(MODULE_KEYS)
    ):
        raise ValidationError("error.tenants.invalid_module_choices", code="invalid_module_choices")


@cache
def _timezones() -> frozenset[str]:
    from zoneinfo import available_timezones

    return frozenset(available_timezones())


def is_valid_timezone(name: str) -> bool:
    return name in _timezones()


def validate_timezone(value: str) -> None:
    if not is_valid_timezone(value):
        raise ValidationError("error.tenants.invalid_timezone", code="invalid_timezone")
