"""Consent records by purpose (sync services).

Who gave it (the legal representative's type and name), the child's own say by age band (recorded at the time:
under 7 informed, 7–11 asked, 12+ their assent must be given; a refusal at any age keeps the consent from holding;
`assent_warning` says when the band rests on an unknown or estimated birth date), the method
(signature, thumbprint, verbal with a witness), the language and text version, the date, an optional end. Withdrawal
is a new state of the same row (who, when, why); nothing is deleted.
"""

from django.db import transaction
from django.utils import timezone

from apps.orphans import choices as c
from apps.orphans import classify
from apps.orphans.models import OrphanChange, OrphanConsent

from . import serialize
from .access import OrphanAccess
from .common import get_file
from .files import _refuse, view_for


def list_sync(charity, access: OrphanAccess, orphan_id) -> list[dict]:
    access.require_full()
    orphan = get_file(charity, orphan_id)
    view = view_for(charity, access)
    return [serialize.consent_out(row, view) for row in orphan.consents.select_related("recorded_by")]


def create_sync(charity, user, access: OrphanAccess, orphan_id, data: dict) -> dict:
    if data["method"] == c.ConsentMethod.VERBAL_WITNESS and not data.get("witness_name", "").strip():
        _refuse("error.orphans.witness_required")
    if data.get("valid_until") and data["valid_until"] < data["given_on"]:
        _refuse("error.orphans.invalid_dates")
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        consent = OrphanConsent.objects.create(
            orphan=orphan,
            purpose=data["purpose"],
            given_by_type=data["given_by_type"],
            given_by_name=data.get("given_by_name", "").strip(),
            child_assent=data.get("child_assent") or c.ChildAssent.NOT_ASKED,
            child_age_band=classify.assent_band(orphan.child.date_of_birth, data["given_on"]),
            method=data["method"],
            witness_name=data.get("witness_name", "").strip(),
            language=data.get("language", "").strip(),
            text_version=data.get("text_version", "").strip(),
            given_on=data["given_on"],
            valid_until=data.get("valid_until"),
            recorded_by=user,
        )
        OrphanChange.objects.create(
            orphan=orphan,
            action="consent",
            fields=[{"field": f"consent.{consent.purpose}", "after": "recorded"}],
            changed_by=user,
        )
    return serialize.consent_out(consent, view_for(charity, access))


def withdraw_sync(charity, user, access: OrphanAccess, orphan_id, consent_id, reason: str) -> dict:
    with transaction.atomic():
        orphan = get_file(charity, orphan_id, for_update=True)
        access.require_edit(orphan)
        consent = OrphanConsent.objects.select_for_update().filter(orphan=orphan, id=consent_id).first()
        if consent is None:
            _refuse("error.orphans.consent_not_found", 404)
        if consent.withdrawn_at is not None:
            _refuse("error.orphans.consent_withdrawn", 409)
        consent.withdrawn_at, consent.withdrawn_by = timezone.now(), user
        consent.withdrawal_reason = reason.strip()
        consent.save()
        OrphanChange.objects.create(
            orphan=orphan,
            action="consent",
            fields=[{"field": f"consent.{consent.purpose}", "after": "withdrawn"}],
            changed_by=user,
        )
    return serialize.consent_out(consent, view_for(charity, access))
