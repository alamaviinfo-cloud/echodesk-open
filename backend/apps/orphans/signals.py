"""What the orphan module does when other rows are saved: the score, the household reassessment, the protection draft and
the "support cut" complaint.

Each handler runs in its own savepoint and never breaks the save that sent it (logged instead). Nothing runs while the
organization itself is being deleted. Notifications go after commit (`tasks.open_task`, `protection`)."""

import logging
from datetime import timedelta

from django.db import transaction
from django.db.models import Q, QuerySet
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from .models import OrphanFile

logger = logging.getLogger(__name__)


def _deleting_organization(origin) -> bool:
    from apps.tenants.models import Charity

    if isinstance(origin, QuerySet):
        return issubclass(origin.model, Charity)
    return isinstance(origin, Charity)


def _guarded(what: str, run) -> None:
    try:
        with transaction.atomic():
            run()
    except Exception:
        logger.exception("orphans: %s failed", what)


@receiver(post_save, sender=OrphanFile, dispatch_uid="orphans-score-on-file-save")
def score_on_file_save(sender, instance: OrphanFile, raw=False, **kwargs):
    if raw:
        return
    from . import scoring

    _guarded("score of a saved file", lambda: scoring.recompute(instance))


def _household_score_later(household_id) -> None:
    """After commit: the roster and the rest of the assessment's save are in by then."""

    def run():
        from . import scoring

        _guarded("household score", lambda: scoring.recompute_household(household_id))

    transaction.on_commit(run)


def _is_new_visit(assessment) -> bool:
    """A new version from another visit (not a correction of the last one, which keeps its visit date)."""
    if assessment.version <= 1 or assessment.previous_id is None:
        return False
    from apps.assessments.models import HouseholdAssessment

    before = HouseholdAssessment.objects.filter(pk=assessment.previous_id).values_list("visit_date", flat=True).first()
    return before is None or assessment.visit_date is None or assessment.visit_date != before


@receiver(post_save, sender="assessments.HouseholdAssessment", dispatch_uid="orphans-assessment-saved")
def assessment_saved(sender, instance, created=False, raw=False, **kwargs):
    if raw or not created:
        return
    if not OrphanFile.objects.filter(household_id=instance.household_id).exists() and not instance.protection_concern:
        return
    from . import protection, visits

    if _is_new_visit(instance):
        _guarded("reassessment link", lambda: visits.link_reassessment(instance))
    _household_score_later(instance.household_id)
    if instance.protection_concern and protection.module_on(instance.charity_id):
        _guarded(
            "protection draft",
            lambda: protection.open_draft(
                instance.charity_id,
                instance.household_id,
                source="assessment",
                assessment=instance,
                user=instance.created_by,
            ),
        )


@receiver(post_delete, sender="assessments.HouseholdAssessment", dispatch_uid="orphans-assessment-deleted")
def assessment_deleted(sender, instance, origin=None, **kwargs):
    if _deleting_organization(origin):
        return
    if OrphanFile.objects.filter(household_id=instance.household_id).exists():
        _household_score_later(instance.household_id)


COMPLAINT_REVIEW_DAYS = 7


@receiver(pre_save, sender="beneficiaries.BeneficiaryFeedback", dispatch_uid="orphans-support-cut-before")
def support_cut_before(sender, instance, raw=False, **kwargs):
    """The stored type of a saved "support cut" row: the review opens on a new complaint or a change to that type,
    never again when staff answer or resolve it."""
    if raw or instance._state.adding or instance.type != sender.Type.SUPPORT_CUT:
        return
    instance._orphans_type_before = sender.objects.filter(pk=instance.pk).values_list("type", flat=True).first()


@receiver(post_save, sender="beneficiaries.BeneficiaryFeedback", dispatch_uid="orphans-support-cut")
def support_cut(sender, instance, created=False, raw=False, **kwargs):
    """A "my support was cut" report from a child with a file, or from anyone of a household with files (usually the mother or
    caregiver): a complaint review task on each open file of the child and of the household, once per complaint.
    The task carries the feedback's id, never its words."""
    from apps.beneficiaries.models import Beneficiary

    if raw or instance.type != sender.Type.SUPPORT_CUT:
        return
    if not created and getattr(instance, "_orphans_type_before", sender.Type.SUPPORT_CUT) == sender.Type.SUPPORT_CUT:
        return
    household_id = instance.household_id
    if household_id is None and instance.beneficiary_id:
        household_id = (
            Beneficiary.objects.filter(pk=instance.beneficiary_id).values_list("household_id", flat=True).first()
        )
    which = Q()
    if instance.beneficiary_id:
        which |= Q(child_id=instance.beneficiary_id)
    if household_id:
        which |= Q(household_id=household_id)
    if not which:
        return
    files = OrphanFile.objects.filter(which, charity_id=instance.charity_id).exclude(
        status__in=("exited", "not_eligible")
    )
    found = list(files.select_related("responsible_worker", "charity"))
    if not found:
        return
    from . import choices as c
    from . import protection, tasks

    if not protection.module_on(instance.charity_id):
        return

    def run():
        from .dates import charity_today

        # Due in a week, so `orphans.task_due` reminds once if nobody has looked at it by then.
        due_on = charity_today(found[0].charity) + timedelta(days=COMPLAINT_REVIEW_DAYS)
        for orphan in found:
            tasks.open_task(
                orphan,
                c.TaskKind.COMPLAINT_REVIEW,
                source="feedback",
                due_on=due_on,
                feedback=instance,
                user=instance.created_by,
            )

    _guarded("complaint task", run)
