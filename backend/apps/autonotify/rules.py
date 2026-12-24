"""A rule as it applies: the built-in spec, then the organization's override, then a scoped one (one application form).

Null fields inherit. The merge also re-applies the spec's limits, so an override saved under an older spec can
never widen what the code allows now (a channel the rule dropped, an offset outside today's range).
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace

from apps.autonotify.contracts import EMAIL, LOCALES, RecordKind, RuleSpec, Template
from apps.autonotify.models import AutoNotifyRule

TEMPLATE_FIELDS = ("subject", "body")
ORG_SCOPE = ("", "")


@dataclass(frozen=True)
class Effective:
    spec: RuleSpec
    enabled: bool
    offset_minutes: int
    channels: tuple[str, ...]
    templates: dict[str, Template]
    # locale -> the fields staff rewrote (at any level).
    customized: dict[str, tuple[str, ...]] = field(default_factory=dict)
    org_override: bool = False
    scope_override: bool = False

    @property
    def key(self) -> str:
        return self.spec.key


def _clamp_offset(spec: RuleSpec, minutes: int | None) -> int:
    if minutes is None or not spec.is_offset:
        return spec.offset_minutes
    return min(max(minutes, spec.min_offset_minutes), spec.max_offset_minutes)


def _channels(spec: RuleSpec, chosen) -> tuple[str, ...]:
    if chosen is None:
        return tuple(spec.default_channels)
    wanted = {EMAIL, *(c for c in chosen if c in spec.channels)}
    return tuple(c for c in spec.channels if c in wanted)


def _templates(spec: RuleSpec, rows: Sequence[AutoNotifyRule]):
    merged = {locale: spec.templates[locale] for locale in LOCALES}
    customized: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        for locale, fields in (row.templates or {}).items():
            if locale not in merged or not isinstance(fields, dict):
                continue
            changes = {name: fields[name] for name in TEMPLATE_FIELDS if isinstance(fields.get(name), str)}
            if changes:
                merged[locale] = replace(merged[locale], **changes)
                customized[locale].update(changes)
    return merged, {locale: tuple(sorted(names)) for locale, names in customized.items()}


def merge(spec: RuleSpec, rows: Sequence[AutoNotifyRule]) -> Effective:
    """`rows` from least to most specific (org-wide first)."""
    enabled, offset, channels = spec.default_enabled, None, None
    for row in rows:
        if row.enabled is not None:
            enabled = row.enabled
        if row.offset_minutes is not None:
            offset = row.offset_minutes
        if row.channels is not None:
            channels = row.channels
    templates, customized = _templates(spec, rows)
    return Effective(
        spec=spec,
        enabled=enabled,
        offset_minutes=_clamp_offset(spec, offset),
        channels=_channels(spec, channels),
        templates=templates,
        customized=customized,
        org_override=any(not row.scope_kind for row in rows),
        scope_override=any(row.scope_kind for row in rows),
    )


Overrides = dict[tuple[str, str], AutoNotifyRule]


def overrides_by_rule(charity, rule_keys: Iterable[str] | None = None) -> dict[str, Overrides]:
    """{rule key: {(scope kind, scope id): row}} of this organization (one query)."""
    rows = AutoNotifyRule.objects.filter(charity=charity)
    if rule_keys is not None:
        rows = rows.filter(rule_key__in=list(rule_keys))
    found: dict[str, Overrides] = defaultdict(dict)
    for row in rows:
        found[row.rule_key][(row.scope_kind, row.scope_id)] = row
    return found


def scopes_of(kind: RecordKind, record) -> list[tuple[str, str]]:
    """The record's scopes, most generic first, the record itself last."""
    parents = list(kind.scopes(record)) if kind.scopes else []
    return [(str(k), str(i)) for k, i in reversed(parents)] + [(kind.key, kind.id_of(record))]


def for_record(spec: RuleSpec, kind: RecordKind, record, overrides: Overrides) -> Effective:
    rows = [overrides[ORG_SCOPE]] if ORG_SCOPE in overrides else []
    rows += [overrides[scope] for scope in scopes_of(kind, record) if scope in overrides]
    return merge(spec, rows)


def for_scope(spec: RuleSpec, overrides: Overrides, scope: tuple[str, str] = ORG_SCOPE) -> Effective:
    rows = [overrides[ORG_SCOPE]] if ORG_SCOPE in overrides else []
    if scope != ORG_SCOPE and scope in overrides:
        rows.append(overrides[scope])
    return merge(spec, rows)


def scoped_offsets(spec: RuleSpec, overrides: Overrides) -> set[int]:
    """Every offset some record of the organization may use: the org-wide one and each scoped override's."""
    offsets = {for_scope(spec, overrides).offset_minutes}
    for scope in overrides:
        if scope != ORG_SCOPE:
            offsets.add(for_scope(spec, overrides, scope).offset_minutes)
    return offsets
