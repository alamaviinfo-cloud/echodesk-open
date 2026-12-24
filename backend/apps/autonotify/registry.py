"""The record kinds and built-in rules every installed app declares in `apps/<app>/autonotify.py`.

Found with `apps.common.discovery` (RECORD_KINDS, RULES), checked once per process (a broken declaration is an
ImproperlyConfigured at the first use, never a silent skip) and cached. Tests swap the whole registry with
`installed(kinds, rules)`.
"""

from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cache

from django.core.exceptions import ImproperlyConfigured

from apps.autonotify import texts
from apps.autonotify.contracts import (
    BELL,
    CATEGORIES,
    CHANNELS,
    EMAIL,
    IMMEDIATE,
    LOCALES,
    OFFSET,
    RecordKind,
    RuleSpec,
)
from apps.common.discovery import app_modules, collect_registry

CONTRACT_MODULE = "autonotify"


@dataclass(frozen=True)
class Registry:
    kinds: dict[str, RecordKind] = field(default_factory=dict)
    rules: dict[str, RuleSpec] = field(default_factory=dict)

    def kind(self, key: str) -> RecordKind | None:
        return self.kinds.get(key)

    def rule(self, key: str) -> RuleSpec | None:
        return self.rules.get(key)

    def kind_of(self, rule: RuleSpec) -> RecordKind:
        return self.kinds[rule.record_kind]

    def allowed_placeholders(self, rule: RuleSpec) -> tuple:
        """Common placeholders first, then the record kind's."""
        return texts.COMMON_PLACEHOLDERS + self.kind_of(rule).placeholders


def _fail(rule: RuleSpec, why: str):
    raise ImproperlyConfigured(f"autonotify rule {rule.key}: {why}")


def _check_texts(registry: Registry, rule: RuleSpec) -> None:
    allowed = {placeholder.key for placeholder in registry.allowed_placeholders(rule)}
    for locale in LOCALES:
        template = rule.templates.get(locale)
        if template is None:
            _fail(rule, f"no {locale} template")
        try:
            texts.check(template.subject, allowed, limit=texts.SUBJECT_MAX, single_line=True)
            texts.check(template.body, allowed, limit=texts.BODY_MAX)
        except texts.TextError as exc:
            _fail(rule, f"{locale} template: {exc.code}")
    for button in rule.links:
        if set(LOCALES) - set(button.label):
            _fail(rule, f"button {button.key} needs a label in {LOCALES}")


def _check_timing(kind: RecordKind, rule: RuleSpec) -> None:
    if rule.trigger not in (OFFSET, IMMEDIATE):
        _fail(rule, f"unknown trigger {rule.trigger!r}")
    if rule.is_offset:
        if kind.anchor(rule.anchor) is None:
            _fail(rule, f"unknown anchor {rule.anchor!r}")
        if kind.candidates is None:
            _fail(rule, "an offset rule needs RecordKind.candidates")
        if not rule.min_offset_minutes <= rule.offset_minutes <= rule.max_offset_minutes:
            _fail(rule, "default offset outside min/max")
        if rule.repeatable:
            _fail(rule, "only immediate rules are repeatable")
    if rule.latest is not None and kind.anchor(rule.latest.anchor) is None:
        _fail(rule, f"unknown deadline anchor {rule.latest.anchor!r}")
    if rule.max_delay_minutes <= 0 or rule.catch_up_minutes <= 0:
        _fail(rule, "max_delay_minutes and catch_up_minutes must be positive")


def _check_rule(registry: Registry, rule: RuleSpec) -> None:
    kind = registry.kind(rule.record_kind)
    if kind is None:
        _fail(rule, f"unknown record kind {rule.record_kind!r}")
    if kind.audience(rule.audience) is None:
        _fail(rule, f"unknown audience {rule.audience!r}")
    if rule.category not in CATEGORIES:
        _fail(rule, f"unknown category {rule.category!r}")
    if EMAIL not in rule.channels or set(rule.channels) - set(CHANNELS):
        _fail(rule, "channels must include email and only known channels")
    if BELL in rule.channels and not kind.audience(rule.audience).staff:
        _fail(rule, "the bell reaches only staff audiences")
    if EMAIL not in rule.default_channels or set(rule.default_channels) - set(rule.channels):
        _fail(rule, "default channels must include email and only the rule's own channels")
    _check_timing(kind, rule)
    _check_texts(registry, rule)


def _check_kind(registry: Registry, kind: RecordKind) -> None:
    unknown = set(kind.scope_kinds) - set(registry.kinds)
    if unknown:
        raise ImproperlyConfigured(f"autonotify record kind {kind.key}: unknown scope kinds {sorted(unknown)}")
    names = [placeholder.key for placeholder in texts.COMMON_PLACEHOLDERS + kind.placeholders]
    if len(names) != len(set(names)):
        raise ImproperlyConfigured(f"autonotify record kind {kind.key}: a placeholder is declared twice")
    if (kind.labels or kind.names) and not kind.view_permission:
        # Titles and names in the send log are shown only to holders of this permission; without one, nobody.
        raise ImproperlyConfigured(f"autonotify record kind {kind.key}: labels/names need a view_permission")


def build(kinds, rules) -> Registry:
    """A checked registry from explicit declarations (discovery and tests)."""
    registry = Registry(
        kinds=collect_registry([type("Kinds", (), {"RECORD_KINDS": tuple(kinds)})], "RECORD_KINDS", what="record kind"),
        rules=collect_registry([type("Rules", (), {"RULES": tuple(rules)})], "RULES", what="autonotify rule"),
    )
    for kind in registry.kinds.values():
        _check_kind(registry, kind)
    for rule in registry.rules.values():
        _check_rule(registry, rule)
    return registry


_override: list[Registry] = []


@cache
def _discovered() -> Registry:
    modules = app_modules(CONTRACT_MODULE)
    kinds = [kind for module in modules for kind in getattr(module, "RECORD_KINDS", ())]
    rules = [rule for module in modules for rule in getattr(module, "RULES", ())]
    return build(kinds, rules)


def current() -> Registry:
    return _override[-1] if _override else _discovered()


def reset_discovery() -> None:
    _discovered.cache_clear()


@contextmanager
def installed(kinds=(), rules=()):
    """Use these declarations instead of the discovered ones (tests)."""
    _override.append(build(kinds, rules))
    try:
        yield _override[-1]
    finally:
        _override.pop()
