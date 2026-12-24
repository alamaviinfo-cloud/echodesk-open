"""A person taken out of the beneficiaries register (deleted, or the creation undone in the change history) leaves
the roster rows that pointed at them waiting for a decision again (`match_status=review`), so the
office can link them to another member or make a new one, instead of rows "linked" to nobody. `former_id` keeps the rows
of one person together."""

from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .models import AssessmentMember


@receiver(pre_delete, sender="beneficiaries.Beneficiary", dispatch_uid="assessments-roster-person-removed")
def _roster_person_removed(sender, instance, **kwargs):
    AssessmentMember.objects.filter(beneficiary_id=instance.pk).update(
        match_status=AssessmentMember.Match.REVIEW, former_id=instance.pk
    )
