"""Finds a contract module in every installed app and collects what it declares.

An app opts into a cross-app registry by shipping `apps/<app>/<name>.py` with a module-level attribute (a tuple of
entries with a unique `key`), for example `apps/orphans/autonotify.py` with its `RULES`. The registry owner caches the
result for the process and exposes a reset for tests.
"""

import importlib
import importlib.util
from collections.abc import Callable, Iterable
from types import ModuleType
from typing import Any

from django.apps import apps as django_apps
from django.core.exceptions import ImproperlyConfigured

# Only our own apps carry contract modules; Django's and third-party apps are never imported.
APP_PREFIX = "apps."


def app_modules(name: str) -> list[ModuleType]:
    """The `apps.<app>.<name>` module of every installed app that has one, in INSTALLED_APPS order."""
    modules = []
    for app_config in django_apps.get_app_configs():
        module_name = f"{app_config.name}.{name}"
        if app_config.name.startswith(APP_PREFIX) and importlib.util.find_spec(module_name) is not None:
            modules.append(importlib.import_module(module_name))
    return modules


def _entry_key(entry: Any) -> str:
    return entry.key


def collect_entries(
    modules: Iterable[Any],
    attribute: str,
    *,
    what: str,
    key: Callable[[Any], str] = _entry_key,
) -> list:
    """Every module's `attribute` entries, in module order; a key declared twice is a configuration
    error naming `what` (modules without the attribute are skipped)."""
    entries = [entry for module in modules for entry in getattr(module, attribute, ())]
    seen: set[str] = set()
    for entry in entries:
        entry_key = key(entry)
        if entry_key in seen:
            raise ImproperlyConfigured(f"Duplicate {what} key: {entry_key}")
        seen.add(entry_key)
    return entries


def collect_registry(
    modules: Iterable[Any],
    attribute: str,
    *,
    what: str,
    key: Callable[[Any], str] = _entry_key,
) -> dict[str, Any]:
    """`collect_entries` as {key: entry}."""
    return {key(entry): entry for entry in collect_entries(modules, attribute, what=what, key=key)}
