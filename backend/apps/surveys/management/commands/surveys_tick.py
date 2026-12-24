"""Daily survey housekeeping (retention). Safe to run twice.

    uv run python manage.py surveys_tick

- A survey with `retention_days` loses its responses older than that (received date), with their photos and
  signatures (files after commit: `apps.files.stored_files`); each deletion is counted in the destruction records.
- Photos and signatures uploaded for a response that never arrived go after `ORPHAN_DAYS`.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.history import context as change_context
from apps.surveys.models import Survey, SurveyMedia, SurveyResponse

# Longer than the offline grace (30 days): a device may upload a photo long before its response arrives.
ORPHAN_DAYS = 35
BATCH = 500


class Command(BaseCommand):
    help = "Delete survey responses past their survey's retention period and photos no response used."

    def handle(self, *args, **options):
        now = timezone.now()
        expired = self._expire_responses(now)
        orphans = self._drop_orphans(now)
        self.stdout.write(f"Deleted {expired} expired responses and {orphans} unused uploads.")

    def _expire_responses(self, now) -> int:
        deleted = 0
        for survey in Survey.objects.exclude(retention_days=None).only("id", "charity_id", "retention_days"):
            cutoff = now - timedelta(days=survey.retention_days)
            while True:
                ids = list(
                    SurveyResponse.objects.filter(survey=survey, received_at__lt=cutoff).values_list("id", flat=True)[
                        :BATCH
                    ]
                )
                if not ids:
                    break
                with (
                    transaction.atomic(),
                    change_context.opened(actor_id=None, source=change_context.Source.SYSTEM, label="survey_retention"),
                ):
                    # Row by row: the media files' post_delete hooks and the change history see each one.
                    for response in SurveyResponse.objects.filter(id__in=ids):
                        response.delete()
                    _record_destruction(survey.charity_id, len(ids))
                deleted += len(ids)
        return deleted

    def _drop_orphans(self, now) -> int:
        cutoff = now - timedelta(days=ORPHAN_DAYS)
        rows = list(SurveyMedia.objects.filter(response=None, created_at__lt=cutoff)[: BATCH * 10])
        with transaction.atomic():
            for row in rows:
                row.delete()
        return len(rows)


def _record_destruction(charity_id, count: int) -> None:
    from apps.destruction.models import DestructionRecord
    from apps.destruction.records import record_destruction

    record_destruction(
        charity_id,
        DestructionRecord.Trigger.PURGE,
        {"survey_responses": count},
        method="delete",
        run_by="job:surveys_tick",
    )
