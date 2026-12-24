"""Delete change history older than the retention period (cron, e.g. weekly).

History keeps ordinary personal data (names in snapshots), so it must not live
forever. Default: 2 years.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.history.models import ChangeLog

DEFAULT_DAYS = 730


class Command(BaseCommand):
    help = "Delete change-history entries older than --days (default 730)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=DEFAULT_DAYS)

    def handle(self, *args, days: int, **options):
        cutoff = timezone.now() - timedelta(days=max(days, 30))
        deleted, _ = ChangeLog.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} history entries older than {days} days"))
