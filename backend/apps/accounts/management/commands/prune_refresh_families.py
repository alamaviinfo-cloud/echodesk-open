"""Delete sign-in records (refresh-token families) whose last token ran out long ago (scheduler, daily).

A family is one sign-in on one browser; once its token expired it can never refresh again, so the
row only says when someone last signed in and is not kept longer than needed.
"""

from django.core.management.base import BaseCommand

from api.auth.sessions import prune_sync

DEFAULT_DAYS = 30


class Command(BaseCommand):
    help = "Delete refresh-token families whose token expired more than --days ago (default 30)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=DEFAULT_DAYS)

    def handle(self, *args, days: int, **options):
        deleted = prune_sync(older_than_days=max(days, 1))
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} expired sign-in records"))
