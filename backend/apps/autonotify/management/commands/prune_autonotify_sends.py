from django.core.management.base import BaseCommand

from apps.autonotify.retention import RETENTION_DAYS, prune


class Command(BaseCommand):
    help = f"Delete automatic-notification send log rows untouched for {RETENTION_DAYS} days (idempotent)."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"{prune()} rows deleted"))
