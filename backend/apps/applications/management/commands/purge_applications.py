"""Retention: erase old rejected applications (weekly job).

    uv run python manage.py purge_applications --days 365

A rejected application older than `--days` is deleted together with the documents
uploaded with it that are still only attached to the record because of it. Accepted
applications are part of the record's file and stay as long as the record does.
Safe to run twice and to stop in the middle (each run takes what is still there).
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.applications.models import ApplicationSubmission
from apps.files.models import CharityFile


class Command(BaseCommand):
    help = "Delete applications rejected more than --days ago, with their documents."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=365)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, days: int, dry_run: bool, **options):
        cutoff = timezone.now() - timedelta(days=days)
        submissions = list(
            ApplicationSubmission.objects.filter(status=ApplicationSubmission.Status.REJECTED, reviewed_at__lt=cutoff)
        )
        file_ids = [meta["file_id"] for s in submissions for meta in s.files or [] if meta.get("file_id")]
        files = list(CharityFile.objects.filter(id__in=file_ids))
        if dry_run:
            self.stdout.write(f"Would delete {len(submissions)} applications and {len(files)} documents.")
            return
        for charity_file in files:
            if charity_file.file:
                charity_file.file.delete(save=False)
            charity_file.delete()
        for submission in submissions:
            submission.delete()
        self.stdout.write(f"Deleted {len(submissions)} applications and {len(files)} documents.")
