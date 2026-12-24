from django.core.management.base import BaseCommand

from apps.autonotify.engine import tick


class Command(BaseCommand):
    help = "Send the automatic notifications that are due (idempotent; every 5 minutes)."

    def handle(self, *args, **options):
        counts = tick()
        summary = ", ".join(f"{key}={value}" for key, value in sorted(counts.items()) if value) or "nothing to do"
        self.stdout.write(self.style.SUCCESS(summary))
