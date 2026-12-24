"""The sealed protection track's automatic parts. The routes live in
`api/orphans/protection.py`; everything there and here is `orphans.protection` only.

- A household assessment saved with its `protection_concern` flag opens a DRAFT concern for the household (only
  while the organization has the orphans module on, and not when an unfinished one is already there).
- A wellbeing form with the protection area scored 1 opens a draft too.
- Protection officers get a neutral notice: no file number, no type, no name — "a new item in the protection track".
- A programme decision on a file whose household has an unfinished concern tells the officers the same neutral way.

Nobody else is ever told anything (no flag on the file: even "the protection officer
has an open item" would spread a suspicion of abuse or neglect to the whole programme team).
"""

import hashlib
import logging

from django.db import transaction

from apps.modules import gate

from . import choices as c

logger = logging.getLogger(__name__)

UNFINISHED = (c.ConcernStatus.DRAFT, c.ConcernStatus.OPEN)


def module_on(charity_id) -> bool:
    return gate.module_enabled_sync(charity_id, "orphans")


def unfinished_for_household(household_id):
    from .models import ProtectionConcern

    return ProtectionConcern.objects.filter(household_id=household_id, status__in=UNFINISHED)


def open_draft(charity_id, household_id, *, source: str, orphan=None, assessment=None, user=None):
    """A draft concern for the household, unless an unfinished one is already there (then None)."""
    from apps.beneficiaries.models import BeneficiaryHousehold

    from .models import ProtectionConcern

    if unfinished_for_household(household_id).exists():
        return None
    concern = ProtectionConcern.objects.create(
        charity_id=charity_id,
        household_id=household_id,
        orphan=orphan,
        # Snapshots: the record keeps them when a delete or a rollback detaches the household or the file.
        household_code=BeneficiaryHousehold.objects.filter(pk=household_id).values_list("code", flat=True).first()
        or "",
        orphan_file_number=orphan.file_number if orphan is not None else "",
        source=source,
        source_assessment=assessment,
        status=c.ConcernStatus.DRAFT,
        created_by=user,
    )
    tell_officers(concern, "new")
    return concern


def tell_officers(concern, occurrence: str) -> None:
    """The neutral notice to the protection officers, after commit (a rolled-back draft tells nobody)."""
    concern_id = concern.pk

    def send():
        from apps.autonotify.engine import fire

        from .models import ProtectionConcern

        found = ProtectionConcern.objects.filter(pk=concern_id).first()
        if found is None:
            return
        if occurrence == "new":
            fire("orphans.protection_new", found)
        else:
            fire("orphans.protection_decision", found, occurrence=occurrence)

    transaction.on_commit(send)


def decision_made(orphan, decision) -> None:
    """A programme decision on a file whose household has an unfinished concern: the officers are told (neutral)."""
    concern = unfinished_for_household(orphan.household_id).order_by("-created_at").first()
    if concern is not None:
        tell_officers(concern, decision_occurrence(concern, decision))


def decision_occurrence(concern, decision) -> str:
    """The send log's dedupe key for one decision's notice: one per decision, but never the decision's id — a send
    row naming it would join the sealed record to a file (`OrphanDecision.orphan`) for whoever reads the log."""
    digest = hashlib.sha256(f"{concern.pk}:{decision.pk}".encode()).hexdigest()[:20]
    return f"decision:{digest}"
