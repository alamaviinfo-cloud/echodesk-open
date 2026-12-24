"""The automatic-notification engine: decide each send, write its row, hand it to its channel.

Two ways in:
- `tick()`: `manage.py autonotify_tick`, every 5 minutes: deferred sends whose time came, then every offset rule of
  every organization (records whose "anchor ± offset" fell due since the last `catch_up_minutes`).
- `fire(rule_key, record, occurrence=…, recipients=…)`: an immediate rule, from the module's service (inside its
  `transaction.atomic()`). The effect is rows; the e-mail leaves after commit.

Every (rule, record, person, channel, occurrence) is one `AutoNotifySend`; its unique constraint makes a send happen
at most once even with two runners racing (the row is written first, the message queued in the same transaction).
For each send, in order: too late? address? For reminder e-mails: consent withdrawn? opted out? Then quiet hours?
daily cap? → queued, deferred (quiet hours / cap, within the rule's latest useful moment) or skipped with a reason.
Logs carry ids only, never a name or an address.
"""

import logging
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.autonotify import channels, optouts, org_settings, staff, times
from apps.autonotify import compose as composing
from apps.autonotify import rules as rule_config
from apps.autonotify.contracts import BELL, TRANSACTIONAL, Recipient, RecordKind, RuleSpec
from apps.autonotify.models import AutoNotifySend
from apps.autonotify.registry import current
from apps.common.contacts import normalize_email
from apps.mailer import attachments as mail_attachments
from apps.modules import gate

logger = logging.getLogger(__name__)

Status = AutoNotifySend.Status
Reason = AutoNotifySend.Reason
HANDED_OVER = (Status.QUEUED, Status.SENT)
DEFERRED_BATCH = 500
# Each record kind with due deferred sends gets at least this many of a run's slots, so one module's backlog (or one
# that keeps raising) never starves the others.
DEFERRED_PER_KIND_MIN = 50
# A deferred send whose module raised waits this long before its next try (after the 1st, 2nd… failure), and is
# closed as `failed/error` after `DEFERRED_MAX_ATTEMPTS` tries.
DEFERRED_RETRY_MINUTES = (5, 15, 60, 240)
DEFERRED_MAX_ATTEMPTS = 5
# What `fire` answers when something under it raised (logged with ids only; the caller's transaction goes on).
FIRE_ERROR = Reason.ERROR


@dataclass
class Target:
    """One send to decide: a rule as it applies to a record, one person, one channel."""

    charity: object
    effective: rule_config.Effective
    kind: RecordKind
    record: object
    record_id: str
    recipient: Recipient
    channel: str
    occurrence: str
    first_due_at: datetime
    latest_at: datetime
    locale: str = ""


@dataclass(frozen=True)
class Decision:
    status: str
    reason: str = ""
    due_at: datetime | None = None


@dataclass
class FireResult:
    """What `fire` did: `reason` when nothing was even tried (module off, rule off), else the rows it wrote."""

    reason: str = ""
    rows: list = field(default_factory=list)


def address_of(target: Target) -> str:
    """Where it goes: the e-mail address, or for the bell the id of a user who is still an active member here."""
    if target.channel == BELL:
        return staff.member_id(target.charity, target.recipient.ref)
    return normalize_email(target.recipient.email)


def compose_for(target: Target) -> composing.Composition:
    return composing.compose(
        target.charity, target.effective, target.kind, target.record, target.recipient, target.locale
    )


def _latest(spec: RuleSpec, kind: RecordKind, record, first_due: datetime) -> datetime:
    bound = first_due + timedelta(minutes=spec.max_delay_minutes)
    if spec.latest is not None:
        anchor_at = kind.anchor(spec.latest.anchor).at(record)
        if anchor_at is not None:
            bound = min(bound, anchor_at + timedelta(minutes=spec.latest.offset_minutes))
    return bound


# ── The decision ──


def _defer(target: Target, until: datetime, reason: str) -> Decision:
    if until > target.latest_at:
        return Decision(Status.SKIPPED, Reason.TOO_LATE if reason == Reason.QUIET_HOURS else reason)
    return Decision(Status.DEFERRED, reason, until)


def _sent_today(charity, now: datetime) -> int:
    start, end = times.day_bounds(charity, now)
    return (
        AutoNotifySend.objects.filter(charity=charity, status__in=HANDED_OVER, sent_at__gte=start, sent_at__lt=end)
        .exclude(category=TRANSACTIONAL)
        .count()
    )


def quiet_until(target: Target, settings, moment: datetime) -> datetime | None:
    """The end of the quiet window `moment` falls in, for a send that waits it out; None = it may go now."""
    if not (target.effective.spec.waits_out_quiet_hours and settings.quiet_hours_enabled):
        return None
    return times.quiet_until(target.charity, moment, settings.quiet_start, settings.quiet_end)


def _person_refusal(target: Target, address: str) -> str:
    """Why this person may not get this message on this channel ("" = they may)."""
    if not address:
        return Reason.NO_ADDRESS
    if target.channel == BELL or target.effective.spec.category == TRANSACTIONAL:
        return ""
    if target.recipient.consent_email is False:
        return Reason.NO_CONSENT
    if optouts.opted_out(target.charity, address):
        return Reason.OPTED_OUT
    return ""


def decide(target: Target, now: datetime, settings) -> Decision:
    if now > target.latest_at:
        return Decision(Status.SKIPPED, Reason.TOO_LATE)
    refused = _person_refusal(target, address_of(target))
    if refused:
        return Decision(Status.SKIPPED, refused)
    quiet_end = quiet_until(target, settings, now)
    if quiet_end is not None:
        return _defer(target, quiet_end, Reason.QUIET_HOURS)
    if target.effective.spec.category != TRANSACTIONAL and _sent_today(target.charity, now) >= settings.daily_cap:
        next_day = times.day_bounds(target.charity, now)[1]
        return _defer(target, quiet_until(target, settings, next_day) or next_day, Reason.DAILY_CAP)
    return Decision(Status.QUEUED)


# ── Writing the row and handing it over ──


def _prepare(target: Target, decision: Decision):
    """The message's content, written now. A failure is a failed send."""
    if decision.status != Status.QUEUED:
        return None, decision
    try:
        composition = compose_for(target)
        mail_attachments.serialize(composition.attachments)
    except Exception:
        logger.exception(
            "autonotify: rule %s could not be written for record %s", target.effective.key, target.record_id
        )
        return None, Decision(Status.FAILED, Reason.RENDER_ERROR)
    return composition, decision


def _row_fields(target: Target, decision: Decision, now: datetime) -> dict:
    return {
        "status": decision.status,
        "reason": decision.reason,
        "locale": target.locale,
        "category": target.effective.spec.category,
        "due_at": decision.due_at or now,
        "sent_at": now if decision.status == Status.QUEUED else None,
    }


def _write(target: Target, decision: Decision, now: datetime, existing_id) -> AutoNotifySend:
    fields = _row_fields(target, decision, now)
    if existing_id is not None:
        AutoNotifySend.objects.filter(pk=existing_id).update(**fields, updated_at=now)
        return AutoNotifySend.objects.get(pk=existing_id)
    return AutoNotifySend.objects.create(
        charity=target.charity,
        rule_key=target.effective.key,
        record_kind=target.kind.key,
        record_id=target.record_id,
        recipient_ref=target.recipient.ref,
        channel=target.channel,
        occurrence=target.occurrence,
        first_due_at=target.first_due_at,
        latest_at=target.latest_at,
        **fields,
    )


def settle(target: Target, now: datetime, existing_id=None) -> AutoNotifySend | None:
    """Decide one send and write it (a new row, or the deferred row `existing_id`); None when another runner
    already holds it. Safe inside a caller's transaction: everything happens in a savepoint."""
    transactional = target.effective.spec.category == TRANSACTIONAL
    target.locale = composing.locale_for(target.charity, target.recipient)
    with transaction.atomic():
        # Sends that count against the daily cap take the organization's settings row first, so the count and the
        # new row are one step.
        settings = org_settings.get(target.charity) if transactional else org_settings.locked(target.charity)
        if existing_id is not None and (
            AutoNotifySend.objects.select_for_update().filter(pk=existing_id, status=Status.DEFERRED).first() is None
        ):
            return None
        composition, decision = _prepare(target, decide(target, now, settings))
        try:
            with transaction.atomic():
                row = _write(target, decision, now, existing_id)
                if row.status == Status.QUEUED:
                    channels.dispatch(target, row, composition, settings, address_of(target))
        except IntegrityError:
            return None
    return row


# ── One rule for one record: every person of its audience, every channel ──


def _recipients(kind: RecordKind, spec: RuleSpec, record, only_refs) -> list[Recipient]:
    audience = kind.audience(spec.audience)
    wanted = set(only_refs) if only_refs is not None else None
    found, seen = [], set()
    for recipient in audience.resolve(record):
        if recipient.ref in seen or (wanted is not None and recipient.ref not in wanted):
            continue
        seen.add(recipient.ref)
        found.append(recipient)
    return found


def deliver(
    charity,
    effective,
    kind: RecordKind,
    record,
    *,
    first_due: datetime,
    now: datetime,
    occurrence="",
    only_refs=None,
    counts: Counter | None = None,
) -> list[AutoNotifySend]:
    spec = effective.spec
    record_id = kind.id_of(record)
    latest = _latest(spec, kind, record, first_due)
    done = set(
        AutoNotifySend.objects.filter(
            charity=charity, rule_key=spec.key, record_id=record_id, occurrence=occurrence
        ).values_list("recipient_ref", "channel")
    )
    rows = []
    for recipient in _recipients(kind, spec, record, only_refs):
        for channel in effective.channels:
            if (recipient.ref, channel) in done:
                continue
            target = Target(
                charity, effective, kind, record, record_id, recipient, channel, occurrence, first_due, latest
            )
            try:
                row = settle(target, now)
            except Exception:
                logger.exception("autonotify: send of rule %s for record %s failed", spec.key, record_id)
                if counts is not None:
                    counts["errors"] += 1
                continue
            if row is not None:
                rows.append(row)
                if counts is not None:
                    counts[row.status] += 1
    return rows


# ── Immediate rules ──


def fire(rule_key: str, record, *, occurrence: str = "", recipients=None, now: datetime | None = None) -> FireResult:
    """Send an immediate rule for `record` now (to `recipients` — refs of its audience — when given).

    Safe inside the module's `transaction.atomic()`: it writes rows only (the e-mail goes
    after commit) and never raises once its arguments are right — anything failing underneath (the module's
    callables, the database) is rolled back to a savepoint, logged with ids and answered `reason="error"`, so the
    caller's transaction goes on. A repeatable rule needs an `occurrence` per change ("documents:<time>"),
    otherwise the second change would be deduped away (ValueError, as for an unknown or offset rule)."""
    registry = current()
    spec = registry.rule(rule_key)
    if spec is None or spec.is_offset:
        raise ValueError(f"{rule_key!r} is not an immediate autonotify rule")
    if spec.repeatable and not occurrence:
        raise ValueError(f"{rule_key!r} is repeatable: name the occurrence")
    kind = registry.kind_of(spec)
    try:
        with transaction.atomic():
            return _fire(spec, kind, record, occurrence=occurrence, recipients=recipients, now=now)
    except Exception:
        logger.exception("autonotify: fire of rule %s failed", spec.key)
        return FireResult(reason=FIRE_ERROR)


def _fire(spec: RuleSpec, kind: RecordKind, record, *, occurrence, recipients, now) -> FireResult:
    from apps.tenants.models import Charity

    charity = Charity.objects.get(pk=kind.charity_id_of(record))
    access = gate.charity_access_sync(charity.pk)
    if access.blocked or (kind.module and kind.module not in access.modules):
        return FireResult(reason=Reason.MODULE_OFF)
    overrides = rule_config.overrides_by_rule(charity, [spec.key]).get(spec.key, {})
    effective = rule_config.for_record(spec, kind, record, overrides)
    if not effective.enabled:
        return FireResult(reason=Reason.RULE_OFF)
    now = now or timezone.now()
    rows = deliver(
        charity, effective, kind, record, first_due=now, now=now, occurrence=occurrence[:64], only_refs=recipients
    )
    return FireResult(rows=rows)


# ── Re-reading a waiting send ──


def resolve(row: AutoNotifySend) -> tuple[Target | None, str]:
    """A stored send as a Target again, read now: (None, reason) when its rule, module, record or person is gone."""
    registry = current()
    spec = registry.rule(row.rule_key)
    if spec is None:
        return None, Reason.RULE_OFF
    kind = registry.kind_of(spec)
    access = gate.charity_access_sync(row.charity_id)
    if access.blocked or (kind.module and kind.module not in access.modules):
        return None, Reason.MODULE_OFF
    record = kind.load(row.charity, [row.record_id]).get(row.record_id)
    if record is None or not belongs_to(kind, record, row.charity_id):
        return None, Reason.GONE
    overrides = rule_config.overrides_by_rule(row.charity, [spec.key]).get(spec.key, {})
    effective = rule_config.for_record(spec, kind, record, overrides)
    if not effective.enabled or row.channel not in effective.channels:
        return None, Reason.RULE_OFF
    recipient = next(iter(_recipients(kind, spec, record, [row.recipient_ref])), None)
    if recipient is None:
        return None, Reason.GONE
    target = Target(
        row.charity,
        effective,
        kind,
        record,
        row.record_id,
        recipient,
        row.channel,
        row.occurrence,
        row.first_due_at,
        row.latest_at or row.due_at,
        locale=row.locale,
    )
    return target, ""


def _close(row: AutoNotifySend, reason: str, now: datetime, status: str = Status.SKIPPED) -> None:
    AutoNotifySend.objects.filter(pk=row.pk, status=Status.DEFERRED).update(
        status=status, reason=reason, updated_at=now
    )


def _retry_later(row: AutoNotifySend, now: datetime) -> str:
    """After a failed try: wait longer, or give up after `DEFERRED_MAX_ATTEMPTS` (or once past the latest moment)."""
    attempts = row.attempts + 1
    retry_at = now + timedelta(minutes=DEFERRED_RETRY_MINUTES[min(attempts, len(DEFERRED_RETRY_MINUTES)) - 1])
    if attempts >= DEFERRED_MAX_ATTEMPTS or (row.latest_at is not None and retry_at > row.latest_at):
        AutoNotifySend.objects.filter(pk=row.pk, status=Status.DEFERRED).update(
            status=Status.FAILED, reason=Reason.ERROR, attempts=attempts, updated_at=now
        )
        return "failed"
    AutoNotifySend.objects.filter(pk=row.pk, status=Status.DEFERRED).update(
        due_at=retry_at, attempts=attempts, updated_at=now
    )
    return "retry"


def _due_deferred(now: datetime) -> list[AutoNotifySend]:
    """This run's share of the waiting sends: every record kind gets slots, the fewest-failed and oldest first."""
    due = AutoNotifySend.objects.filter(status=Status.DEFERRED, due_at__lte=now).select_related("charity")
    kinds = list(due.order_by("record_kind").values_list("record_kind", flat=True).distinct())
    if not kinds:
        return []
    per_kind = max(DEFERRED_PER_KIND_MIN, DEFERRED_BATCH // len(kinds))
    rows = []
    for kind_key in kinds:
        rows.extend(due.filter(record_kind=kind_key).order_by("attempts", "due_at", "id")[:per_kind])
    return rows


def _run_one_deferred(row: AutoNotifySend, now: datetime, counts: Counter) -> None:
    if row.latest_at is not None and now > row.latest_at:
        # Never ask the module again for something that can no longer go.
        _close(row, Reason.TOO_LATE, now)
        counts[f"skipped:{Reason.TOO_LATE}"] += 1
        return
    with transaction.atomic():
        target, reason = resolve(row)
        if target is None:
            _close(row, reason, now)
            counts[f"skipped:{reason}"] += 1
            return
        settled = settle(target, now, existing_id=row.pk)
    if settled is not None:
        counts[f"deferred→{settled.status}"] += 1


def run_deferred(now: datetime, counts: Counter) -> None:
    for row in _due_deferred(now):
        try:
            _run_one_deferred(row, now, counts)
        except Exception:
            logger.exception("autonotify: deferred send %s failed", row.pk)
            counts["errors"] += 1
            counts[f"deferred:{_retry_later(row, now)}"] += 1


# ── Offset rules ──


def belongs_to(kind: RecordKind, record, charity_id) -> bool:
    """The tenant guard on what a module's callables hand back: the record is this organization's."""
    return str(kind.charity_id_of(record)) == str(charity_id)


def offset_occurrence(charity, anchor_at: datetime) -> str:
    """An offset send's occurrence: the anchor's local date. When the record's date moves (a visit put off to
    another day) its reminders go again for the new date; a time change on the same day, a later tick or a second
    runner does not repeat them."""
    return f"on:{times.local(charity, anchor_at).date().isoformat()}"


def _due_records(charity, spec: RuleSpec, kind: RecordKind, overrides, now: datetime):
    """(effective rule, record, due time, occurrence) for every record of this organization due in the catch-up
    window."""
    window = timedelta(minutes=spec.catch_up_minutes)
    anchor = kind.anchor(spec.anchor)
    for offset in sorted(rule_config.scoped_offsets(spec, overrides)):
        shift = timedelta(minutes=offset)
        for record in kind.candidates(charity, spec.anchor, now - window - shift, now - shift):
            if not belongs_to(kind, record, charity.pk):
                logger.error("autonotify: %s candidates returned another organization's record", kind.key)
                continue
            effective = rule_config.for_record(spec, kind, record, overrides)
            if not effective.enabled or effective.offset_minutes != offset:
                continue
            anchor_at = anchor.at(record)
            if anchor_at is None:
                continue
            due = anchor_at + shift
            if now - window <= due <= now:
                yield effective, record, due, offset_occurrence(charity, anchor_at)


def _any_enabled(spec: RuleSpec, overrides) -> bool:
    return any(rule_config.for_scope(spec, overrides, scope).enabled for scope in [rule_config.ORG_SCOPE, *overrides])


def run_charity(charity, offset_rules, now: datetime, counts: Counter) -> None:
    access = gate.charity_access_sync(charity.pk)
    if access.blocked:
        return
    registry = current()
    overrides = rule_config.overrides_by_rule(charity, [spec.key for spec in offset_rules])
    for spec in offset_rules:
        kind = registry.kind_of(spec)
        if kind.module and kind.module not in access.modules:
            continue
        rule_overrides = overrides.get(spec.key, {})
        if not _any_enabled(spec, rule_overrides):
            continue
        for effective, record, due, occurrence in _due_records(charity, spec, kind, rule_overrides, now):
            deliver(charity, effective, kind, record, first_due=due, now=now, occurrence=occurrence, counts=counts)


def tick(now: datetime | None = None) -> Counter:
    """One run of the runner (idempotent: a second run at the same moment sends nothing new)."""
    from apps.tenants.models import Charity

    now = now or timezone.now()
    counts: Counter = Counter()
    run_deferred(now, counts)
    offset_rules = [spec for spec in current().rules.values() if spec.is_offset]
    if not offset_rules:
        return counts
    for charity in Charity.objects.order_by("created_at").iterator():
        try:
            run_charity(charity, offset_rules, now, counts)
        except Exception:
            # One organization's broken data never stops the others.
            logger.exception("autonotify: tick failed for organization %s", charity.pk)
            counts["errors"] += 1
    return counts
