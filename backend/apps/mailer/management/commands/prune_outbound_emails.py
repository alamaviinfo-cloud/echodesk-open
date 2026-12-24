"""Blank the content of e-mails sent or given up more than a week ago."""

from django.core.management.base import BaseCommand

from apps.mailer.retention import CONTENT_DAYS, prune


class Command(BaseCommand):
    help = f"Blank body, context, attachments and headers of mails finished over {CONTENT_DAYS} days ago (idempotent)."

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"{prune()} mails blanked"))
