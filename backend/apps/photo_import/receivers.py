"""A rolled-back import batch takes the source scans of the photo draft it came from.

The importers are not changed: their rollback saves the batch with its rolled-back state, and these receivers drop the
pages once that transaction commits. The daily sweep (`photo_import_tick --retention`) catches anything missed.
"""

from functools import partial

from django.db import transaction
from django.db.models.signals import post_save


def _orphan_import_saved(sender, instance, created, **kwargs):
    from apps.orphans.models import OrphanImport

    from . import retention

    if not created and instance.state == OrphanImport.State.ROLLED_BACK:
        transaction.on_commit(partial(retention.batch_rolled_back, orphan_import_id=instance.pk), robust=True)


def _assessment_import_saved(sender, instance, created, **kwargs):
    from apps.assessments.models import AssessmentImport

    from . import retention

    if not created and instance.status == AssessmentImport.Status.ROLLED_BACK:
        transaction.on_commit(partial(retention.batch_rolled_back, assessment_import_id=instance.pk), robust=True)


def connect() -> None:
    post_save.connect(
        _orphan_import_saved, sender="orphans.OrphanImport", weak=False, dispatch_uid="photo-import-orphan-rollback"
    )
    post_save.connect(
        _assessment_import_saved,
        sender="assessments.AssessmentImport",
        weak=False,
        dispatch_uid="photo-import-assessment-rollback",
    )
