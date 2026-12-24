"""The organization's own settings: identity, locale, brand (logo and color) and its modules on/off. Sync functions;
routes call them through `sync_to_async`.
"""

import secrets

from django.core.files.base import ContentFile
from django.db import transaction

from apps.modules import gate
from apps.modules.catalog import MODULES_BY_KEY, module_states
from apps.tenants.models import Charity
from apps.tenants.organization import is_hex_color, is_valid_timezone

MAX_LOGO_BYTES = 2 * 1024 * 1024


class OrganizationError(Exception):
    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


# ── Settings (PATCH /charities/{id}) ──


def _check_identity_fields(data: dict) -> None:
    color = data.get("primary_color")
    if color:
        if not is_hex_color(color):
            raise OrganizationError("error.tenants.invalid_color")
        data["primary_color"] = color.upper()
    timezone_name = data.get("timezone")
    if timezone_name is not None and not is_valid_timezone(timezone_name):
        raise OrganizationError("error.tenants.invalid_timezone")


def update_charity_sync(charity_id, data: dict) -> Charity:
    _check_identity_fields(data)
    with transaction.atomic():
        # of=self: base_currency is nullable (an outer join), which Postgres cannot lock.
        charity = Charity.objects.select_for_update(of=("self",)).select_related("base_currency").get(id=charity_id)
        for field, value in data.items():
            setattr(charity, field, value)
        charity.save()
    return charity


# ── Logo ──

_PNG = b"\x89PNG\r\n\x1a\n"
_JPEG = b"\xff\xd8\xff"


def _logo_extension(content: bytes) -> str:
    """The file type read from the bytes themselves (the browser's content type is not trusted)."""
    if content.startswith(_PNG):
        return "png"
    if content.startswith(_JPEG):
        return "jpg"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "webp"
    raise OrganizationError("error.tenants.logo_invalid_type")


def _delete_logo_file(name: str) -> None:
    if not name:
        return
    storage = Charity._meta.get_field("logo").storage
    try:
        storage.delete(name)
    except OSError:
        pass  # a missing file is already gone


def set_logo_sync(charity_id, content: bytes) -> Charity:
    if len(content) > MAX_LOGO_BYTES:
        raise OrganizationError("error.tenants.logo_too_large", 413)
    if not content:
        raise OrganizationError("error.tenants.logo_invalid_type")
    extension = _logo_extension(content)
    charity = Charity.objects.select_related("base_currency").get(id=charity_id)
    previous = charity.logo.name if charity.logo else ""
    # A new name per upload, so browsers and CDNs never show the old logo from cache.
    charity.logo.save(f"{charity.id}-{secrets.token_hex(4)}.{extension}", ContentFile(content), save=False)
    charity.save(update_fields=["logo", "updated_at"])
    if previous and previous != charity.logo.name:
        transaction.on_commit(lambda: _delete_logo_file(previous))
    return charity


def clear_logo_sync(charity_id) -> Charity:
    charity = Charity.objects.select_related("base_currency").get(id=charity_id)
    previous = charity.logo.name if charity.logo else ""
    if previous:
        charity.logo = ""
        charity.save(update_fields=["logo", "updated_at"])
        transaction.on_commit(lambda: _delete_logo_file(previous))
    return charity


# ── Module choices ──


def list_module_states_sync(charity_id) -> list[dict]:
    return module_states(Charity.objects.get(id=charity_id))


def set_module_choice_sync(charity_id, key: str, enabled: bool) -> list[dict]:
    module = MODULES_BY_KEY.get(key)
    if module is None:
        raise OrganizationError("error.tenants.module_not_found", 404)
    with transaction.atomic():
        charity = Charity.objects.select_for_update().get(id=charity_id)
        choices = dict(charity.module_choices or {})
        # Only a choice that differs from the default is stored, so a later change of the defaults still reaches
        # organizations that never touched the module.
        if enabled == module.default_on:
            choices.pop(key, None)
        else:
            choices[key] = enabled
        if choices != (charity.module_choices or {}):
            charity.module_choices = choices
            charity.save(update_fields=["module_choices", "updated_at"])
    gate.invalidate(charity.id)
    return module_states(charity)
