"""The automatic-notification settings screen: rules as they apply, their overrides, preview, settings, send log.

Only rules whose module is on for the organization are listed or reachable (`error.autonotify.rule_not_found`
otherwise). A scope (`"applications.form:<id>"`) must be the rule's record kind or one of its declared parents, a record
of this organization, and the viewer must hold that kind's view permission. Previews use sample values only.
"""

from dataclasses import replace

from django.db import transaction
from fastapi import HTTPException, status

from apps.autonotify import compose as composing
from apps.autonotify import org_settings, registry, retention, staff, texts
from apps.autonotify import rules as rule_config
from apps.autonotify.channels import AUTOMATIC_HEADERS
from apps.autonotify.contracts import EMAIL, LOCALES, TRANSACTIONAL, RuleSpec, Template
from apps.autonotify.engine import belongs_to
from apps.autonotify.models import AutoNotifyRule, AutoNotifySend
from apps.mailer.services import frontend_link, is_safe_sender_label, queue_email, render_email
from apps.modules import gate
from apps.orphans import shield
from apps.rbac.services import RBACService

RULE_NOT_FOUND = "error.autonotify.rule_not_found"
INVALID_SCOPE = "error.autonotify.invalid_scope"
SCOPE_NOT_FOUND = "error.autonotify.scope_not_found"
PERMISSION_DENIED = "error.auth.permission_denied"
INVALID_SENDER_NAME = "error.autonotify.invalid_sender_name"
REPLY_TO_NOT_ALLOWED = "error.autonotify.reply_to_not_allowed"


def _error(code: str, status_code: int = 422):
    return HTTPException(status_code=status_code, detail=code)


def _modules_on(charity) -> set[str]:
    return set(gate.charity_access_sync(charity.pk).modules)


def _visible(spec: RuleSpec, modules: set[str]) -> bool:
    module = registry.current().kind_of(spec).module
    return module is None or module in modules


def _spec(charity, rule_key: str) -> RuleSpec:
    spec = registry.current().rule(rule_key)
    if spec is None or not _visible(spec, _modules_on(charity)):
        raise _error(RULE_NOT_FOUND, status.HTTP_404_NOT_FOUND)
    return spec


def _may_see_kind(user, charity, kind) -> bool:
    """The kind's own read permission; a kind that declares none (protection notices) is seen by nobody. Orphan-module
    kinds also need a sign-in that unlocked the orphan section, like the children themselves (`apps.orphans.shield`)."""
    if kind is None or not kind.view_permission:
        return False
    if kind.module == "orphans" and not shield.sees_orphan_children(user, charity):
        return False
    return RBACService.is_owner(user, charity) or RBACService.has_permission(user, charity, kind.view_permission)


def _scope_record(charity, user, kind_key: str, record_id: str):
    """The scope's record: a known kind the viewer may see (403), a record of this organization they see (404)."""
    scope_kind = registry.current().kind(kind_key)
    if scope_kind is None or not record_id or len(record_id) > 64:
        raise _error(INVALID_SCOPE)
    if not _may_see_kind(user, charity, scope_kind):
        raise _error(PERMISSION_DENIED, status.HTTP_403_FORBIDDEN)
    record = scope_kind.load(charity, [record_id]).get(record_id)
    if record is None or not belongs_to(scope_kind, record, charity.pk):
        raise _error(SCOPE_NOT_FOUND, status.HTTP_404_NOT_FOUND)
    return record


def parse_scope(charity, user, spec: RuleSpec, scope: str | None) -> tuple[str, str]:
    """ "" → the organization; "kind:id" → that record, checked against the rule, the organization and the viewer."""
    if not scope:
        return rule_config.ORG_SCOPE
    kind = registry.current().kind_of(spec)
    kind_key, _, record_id = scope.partition(":")
    if kind_key not in {kind.key, *kind.scope_kinds}:
        raise _error(INVALID_SCOPE)
    _scope_record(charity, user, kind_key, record_id)
    return kind_key, record_id


# ── Rule DTOs ──


def _template_out(template: Template) -> dict:
    return {"subject": template.subject, "body": template.body}


def _samples(placeholder) -> dict[str, str]:
    return {locale: texts.sample_of(placeholder, locale) for locale in LOCALES}


def _state(effective: rule_config.Effective, offset: bool) -> dict:
    return {
        "enabled": effective.enabled,
        "offset_minutes": effective.offset_minutes if offset else None,
        "channels": list(effective.channels),
    }


def rule_out(spec: RuleSpec, effective: rule_config.Effective, scope: tuple[str, str], row, org_effective=None) -> dict:
    current = registry.current()
    kind = current.kind_of(spec)
    anchor = kind.anchor(spec.anchor) if spec.is_offset else None
    audience = kind.audience(spec.audience)
    offset = spec.is_offset
    return {
        "key": spec.key,
        "label_key": spec.label_key,
        "description_key": spec.description_key,
        "module": kind.module,
        "record_kind": kind.key,
        "record_kind_label_key": kind.label_key,
        "category": spec.category,
        "trigger": spec.trigger,
        "anchor": spec.anchor or None,
        "anchor_label_key": anchor.label_key if anchor else None,
        "offset_minutes": effective.offset_minutes if offset else None,
        "default_offset_minutes": spec.offset_minutes if offset else None,
        "min_offset_minutes": spec.min_offset_minutes if offset else None,
        "max_offset_minutes": spec.max_offset_minutes if offset else None,
        "audience": spec.audience,
        "audience_label_key": audience.label_key,
        "audience_is_staff": audience.staff,
        "enabled": effective.enabled,
        "default_enabled": spec.default_enabled,
        "channels": list(effective.channels),
        "allowed_channels": list(spec.channels),
        "default_channels": list(spec.default_channels),
        "quiet_hours": spec.waits_out_quiet_hours,
        "unsubscribe_link": spec.category != TRANSACTIONAL,
        # The editor warns: a transactional text must stay transactional (no promotion).
        "transactional_note": spec.category == TRANSACTIONAL,
        "repeatable": spec.repeatable,
        "has_attachments": spec.attachments is not None,
        "templates": {
            locale: {
                **_template_out(effective.templates[locale]),
                "customized": list(effective.customized.get(locale, ())),
            }
            for locale in LOCALES
        },
        "default_templates": {locale: _template_out(spec.templates[locale]) for locale in LOCALES},
        "placeholders": [
            {"key": p.key, "label_key": p.label_key, "sample": _samples(p)} for p in current.allowed_placeholders(spec)
        ],
        "buttons": [{"key": b.key, "label": dict(b.label), "primary": b.primary} for b in spec.links],
        "scope": f"{scope[0]}:{scope[1]}" if scope != rule_config.ORG_SCOPE else None,
        "scope_kinds": [kind.key, *kind.scope_kinds],
        "overridden": {"org": effective.org_override, "scope": effective.scope_override},
        # A scoped rule also says how the organization's own rule stands (the record's tab shows "as the
        # organization" without a second request); null org-wide.
        "org_state": _state(org_effective, offset) if org_effective is not None else None,
        "updated_at": row.updated_at if row is not None else None,
    }


def _org_effective(spec: RuleSpec, overrides, scope: tuple[str, str]):
    return rule_config.for_scope(spec, overrides) if scope != rule_config.ORG_SCOPE else None


def _one(charity, spec: RuleSpec, scope: tuple[str, str]) -> dict:
    overrides = rule_config.overrides_by_rule(charity, [spec.key]).get(spec.key, {})
    effective = rule_config.for_scope(spec, overrides, scope)
    return rule_out(spec, effective, scope, overrides.get(scope), _org_effective(spec, overrides, scope))


def list_rules_sync(charity, user, *, module=None, record_kind=None, scope=None) -> list[dict]:
    modules = _modules_on(charity)
    specs = [spec for spec in registry.current().rules.values() if _visible(spec, modules)]
    current = registry.current()
    if module:
        specs = [s for s in specs if current.kind_of(s).module == module]
    if record_kind:
        specs = [s for s in specs if s.record_kind == record_kind]
    if scope:
        scope_kind = scope.partition(":")[0]
        specs = [s for s in specs if scope_kind in {s.record_kind, *current.kind_of(s).scope_kinds}]
    overrides = rule_config.overrides_by_rule(charity, [s.key for s in specs])
    result = []
    for spec in sorted(specs, key=lambda s: s.key):
        parsed = parse_scope(charity, user, spec, scope)
        rule_overrides = overrides.get(spec.key, {})
        effective = rule_config.for_scope(spec, rule_overrides, parsed)
        org_effective = _org_effective(spec, rule_overrides, parsed)
        result.append(rule_out(spec, effective, parsed, rule_overrides.get(parsed), org_effective))
    return result


def get_rule_sync(charity, user, rule_key: str, scope: str | None) -> dict:
    spec = _spec(charity, rule_key)
    return _one(charity, spec, parse_scope(charity, user, spec, scope))


# ── Changing a rule ──


def _clean_offset(spec: RuleSpec, value):
    if value is None:
        return None
    if not spec.is_offset:
        raise _error("error.autonotify.offset_not_allowed")
    if not spec.min_offset_minutes <= value <= spec.max_offset_minutes:
        raise _error("error.autonotify.offset_out_of_range")
    return value


def _clean_channels(spec: RuleSpec, value):
    if value is None:
        return None
    if EMAIL not in value:
        raise _error("error.autonotify.email_required")
    if set(value) - set(spec.channels):
        raise _error("error.autonotify.channel_not_allowed")
    return [channel for channel in spec.channels if channel in value]


def _clean_field(spec: RuleSpec, name: str, value: str) -> str:
    allowed = {p.key for p in registry.current().allowed_placeholders(spec)}
    limits = {"subject": texts.SUBJECT_MAX, "body": texts.BODY_MAX}
    try:
        return texts.check(value, allowed, limit=limits[name], single_line=name != "body")
    except texts.TextError as exc:
        raise _error(exc.code) from exc


def _merge_templates(spec: RuleSpec, stored: dict, patch: dict) -> dict:
    merged = {locale: dict(fields) for locale, fields in (stored or {}).items() if isinstance(fields, dict)}
    for locale, fields in patch.items():
        if fields is None:
            merged.pop(locale, None)
            continue
        current = merged.setdefault(locale, {})
        for name, value in fields.items():
            if value is None:
                current.pop(name, None)
            else:
                current[name] = _clean_field(spec, name, value)
        if not current:
            merged.pop(locale)
    return merged


def update_rule_sync(charity, user, rule_key: str, scope: str | None, data: dict) -> dict:
    spec = _spec(charity, rule_key)
    scope_kind, scope_id = parse_scope(charity, user, spec, scope)
    with transaction.atomic():
        row = (
            AutoNotifyRule.objects.select_for_update()
            .filter(charity=charity, rule_key=spec.key, scope_kind=scope_kind, scope_id=scope_id)
            .first()
        ) or AutoNotifyRule(charity=charity, rule_key=spec.key, scope_kind=scope_kind, scope_id=scope_id)
        if "enabled" in data:
            row.enabled = data["enabled"]
        if "offset_minutes" in data:
            row.offset_minutes = _clean_offset(spec, data["offset_minutes"])
        if "channels" in data:
            row.channels = _clean_channels(spec, data["channels"])
        if "templates" in data and data["templates"] is not None:
            row.templates = _merge_templates(spec, row.templates, data["templates"])
        row.updated_by = user
        if row.enabled is None and row.offset_minutes is None and row.channels is None and not row.templates:
            # Nothing differs any more: no row, so the rule follows the built-in (or org-wide) one again.
            if not row._state.adding:
                row.delete()
        else:
            row.save()
    return _one(charity, spec, (scope_kind, scope_id))


def reset_rule_sync(charity, user, rule_key: str, scope: str | None) -> None:
    spec = _spec(charity, rule_key)
    scope_kind, scope_id = parse_scope(charity, user, spec, scope)
    with transaction.atomic():
        for row in AutoNotifyRule.objects.filter(
            charity=charity, rule_key=spec.key, scope_kind=scope_kind, scope_id=scope_id
        ):
            row.delete()  # one by one: the change history records it (undo brings it back)


# ── Preview and "send to me" ──


def _previewed(charity, user, rule_key: str, scope: str | None, data: dict):
    spec = _spec(charity, rule_key)
    parsed = parse_scope(charity, user, spec, scope)
    overrides = rule_config.overrides_by_rule(charity, [spec.key]).get(spec.key, {})
    effective = rule_config.for_scope(spec, overrides, parsed)
    locale = data.get("locale") or composing.locale_for(charity)
    draft = {k: v for k, v in (data.get("draft") or {}).items() if v is not None}
    if draft:
        changes = {name: _clean_field(spec, name, value) for name, value in draft.items()}
        templates = {
            **effective.templates,
            locale: Template(**{**_template_out(effective.templates[locale]), **changes}),
        }
        effective = replace(effective, templates=templates)
    current = registry.current()
    composition = composing.compose_sample(
        charity, effective, current.kind_of(spec), current.allowed_placeholders(spec), locale
    )
    return effective, composition


def _sample_context(charity, effective, composition, settings, *, test: bool) -> dict:
    sample_link = frontend_link("") if effective.spec.category != TRANSACTIONAL else ""
    return composing.email_context(
        charity,
        effective,
        composition,
        unsubscribe_url=sample_link,
        replyable=bool(settings.reply_to),
        test=test,
    )


def preview_sync(charity, user, rule_key: str, scope: str | None, data: dict) -> dict:
    effective, composition = _previewed(charity, user, rule_key, scope, data)
    settings = org_settings.get(charity)
    rendered = render_email(
        composing.TEMPLATE_KEY,
        _sample_context(charity, effective, composition, settings, test=False),
        composition.locale,
    )
    return {
        "locale": composition.locale,
        "subject": rendered.subject,
        "body_text": rendered.body_text,
        "body_html": rendered.body_html,
    }


def _mask(address: str) -> str:
    local, _, domain = address.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


def send_test_sync(charity, user, rule_key: str, scope: str | None, data: dict) -> dict:
    if not user.email_verified_at:
        raise _error("error.autonotify.email_unverified", status.HTTP_409_CONFLICT)
    effective, composition = _previewed(charity, user, rule_key, scope, data)
    settings = org_settings.get(charity)
    with transaction.atomic():
        queue_email(
            user.email,
            composing.TEMPLATE_KEY,
            _sample_context(charity, effective, composition, settings, test=True),
            locale=composition.locale,
            charity=charity,
            reply_to=settings.reply_to,
            from_name=org_settings.sender_name(charity, settings),
            headers=AUTOMATIC_HEADERS,
        )
    return {"sent_to": _mask(user.email)}


# ── Settings ──


def _settings_out(charity, settings) -> dict:
    return {
        "quiet_hours_enabled": settings.quiet_hours_enabled,
        "quiet_start": settings.quiet_start.strftime("%H:%M"),
        "quiet_end": settings.quiet_end.strftime("%H:%M"),
        "daily_cap": settings.daily_cap,
        "sender_name": settings.sender_name,
        "reply_to": settings.reply_to,
        "timezone": charity.timezone,
        "default_locale": charity.default_locale,
        "retention_days": retention.RETENTION_DAYS,
        "updated_at": settings.updated_at if settings.pk else None,
    }


def get_settings_sync(charity) -> dict:
    return _settings_out(charity, org_settings.get(charity))


def _platform_domains() -> set[str]:
    """The domains the platform sends from (EMAIL__FROM_ADDRESS)."""
    from email.utils import parseaddr

    from django.conf import settings as django_settings

    from config import settings as app_settings

    addresses = (app_settings.email.from_address, parseaddr(django_settings.DEFAULT_FROM_EMAIL)[1])
    domains = {address.rpartition("@")[2] for address in addresses if "@" in address}
    return {domain.strip().lower().rstrip(".") for domain in domains if domain and domain.strip()}


def _clean_reply_to(value: str) -> str:
    """An organization's own address only: never one on the platform's domains (replies would look like
    ours)."""
    address = (value or "").strip().lower()
    domain = address.rpartition("@")[2].rstrip(".")
    if address and any(domain == own or domain.endswith(f".{own}") for own in _platform_domains()):
        raise _error(REPLY_TO_NOT_ALLOWED)
    return address


def update_settings_sync(charity, user, data: dict) -> dict:
    name = " ".join((data.get("sender_name") or "").split())
    if not is_safe_sender_label(name):
        raise _error(INVALID_SENDER_NAME)
    reply_to = _clean_reply_to(data.get("reply_to") or "")
    with transaction.atomic():
        settings = org_settings.get(charity)
        settings.quiet_hours_enabled = data["quiet_hours_enabled"]
        settings.quiet_start = data["quiet_start"].replace(second=0, microsecond=0, tzinfo=None)
        settings.quiet_end = data["quiet_end"].replace(second=0, microsecond=0, tzinfo=None)
        settings.daily_cap = data["daily_cap"]
        settings.sender_name = name
        settings.reply_to = reply_to
        settings.updated_by = user
        settings.save()
    return _settings_out(charity, settings)


# ── Send log ──


def _live_names(charity, user, rows) -> tuple[dict, dict]:
    """{(kind, id): title} and {(kind, ref): name}, only for kinds the viewer may see and whose module is on."""
    current, modules = registry.current(), _modules_on(charity)
    labels, names = {}, {}
    by_kind: dict[str, list] = {}
    for row in rows:
        by_kind.setdefault(row.record_kind, []).append(row)
    for kind_key, kind_rows in by_kind.items():
        kind = current.kind(kind_key)
        if kind is None or (kind.module and kind.module not in modules) or not _may_see_kind(user, charity, kind):
            continue
        ids = sorted({row.record_id for row in kind_rows})
        refs = sorted({row.recipient_ref for row in kind_rows})
        if kind.labels:
            labels.update({(kind_key, i): t for i, t in kind.labels(charity, ids).items()})
        found = dict(kind.names(charity, refs)) if kind.names else {}
        found.update(staff.names(charity, refs))
        names.update({(kind_key, ref): n for ref, n in found.items()})
    return labels, names


def _visible_kinds(charity, user) -> list[str]:
    """Record kinds whose rows this viewer may list: the module is on and they hold the kind's read permission."""
    modules = _modules_on(charity)
    return [
        kind.key
        for kind in registry.current().kinds.values()
        if (kind.module is None or kind.module in modules) and _may_see_kind(user, charity, kind)
    ]


_SCOPE_LOAD_CHUNK = 500


def _under_scope(charity, kind, scope: tuple[str, str]) -> list[str]:
    """Ids of this kind's logged records whose `scopes(record)` name the scope (a form's applications)."""
    logged = list(
        AutoNotifySend.objects.filter(charity=charity, record_kind=kind.key)
        .order_by("record_id")
        .values_list("record_id", flat=True)
        .distinct()
    )
    found = []
    for start in range(0, len(logged), _SCOPE_LOAD_CHUNK):
        records = kind.load(charity, logged[start : start + _SCOPE_LOAD_CHUNK])
        found += [
            record_id
            for record_id, record in records.items()
            if belongs_to(kind, record, charity.pk)
            and scope in {(str(k), str(i)) for k, i in (kind.scopes(record) if kind.scopes else ())}
        ]
    return found


def _scope_filter(charity, user, scope: str, visible: list[str]):
    """Rows of the scope record itself and of records under it (`scopes`), among the kinds the viewer sees."""
    from django.db.models import Q

    kind_key, _, record_id = scope.partition(":")
    _scope_record(charity, user, kind_key, record_id)
    current = registry.current()
    wanted = Q(record_kind=kind_key, record_id=record_id)
    for key in visible:
        kind = current.kind(key)
        if key != kind_key and kind_key in kind.scope_kinds:
            wanted |= Q(record_kind=key, record_id__in=_under_scope(charity, kind, (kind_key, record_id)))
    return wanted


def log_sync(charity, user, filters: dict, page: int, page_size: int) -> dict:
    """The send log, only rows of record kinds the viewer may see (others are not listed at all); with `scope`
    ("applications.form:<id>") the rows of that record and of the records under it."""
    from django.db.models import F

    visible = _visible_kinds(charity, user)
    rows = AutoNotifySend.objects.filter(charity=charity, record_kind__in=visible)
    if filters.get("scope"):
        rows = rows.filter(_scope_filter(charity, user, filters["scope"], visible))
    for field in ("rule_key", "record_kind", "record_id", "channel", "status", "reason"):
        if filters.get(field):
            rows = rows.filter(**{field: filters[field]})
    if filters.get("since"):
        rows = rows.filter(created_at__gte=filters["since"])
    if filters.get("until"):
        rows = rows.filter(created_at__lt=filters["until"])
    total = rows.count()
    window = list(
        rows.annotate(delivery=F("email__status")).order_by("-created_at", "-id")[
            (page - 1) * page_size : page * page_size
        ]
    )
    labels, names = _live_names(charity, user, window)
    current = registry.current()
    items = []
    for row in window:
        spec = current.rule(row.rule_key)
        items.append(
            {
                "id": row.id,
                "rule_key": row.rule_key,
                "rule_label_key": spec.label_key if spec else None,
                "record_kind": row.record_kind,
                "record_id": row.record_id,
                "record_label": labels.get((row.record_kind, row.record_id)),
                "recipient_ref": row.recipient_ref,
                "recipient_name": names.get((row.record_kind, row.recipient_ref)),
                "channel": row.channel,
                "occurrence": row.occurrence,
                "category": row.category,
                "status": row.status,
                "reason": row.reason,
                "delivery": row.delivery if row.channel == EMAIL else None,
                "locale": row.locale,
                "due_at": row.due_at,
                "sent_at": row.sent_at,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
            }
        )
    return {"items": items, "total": total, "page": page, "page_size": page_size}
