from django.core.management.base import BaseCommand

from apps.mailer.services import deliver_pending


class Command(BaseCommand):
    help = "Send queued e-mails the background threads missed and retry failed ones whose backoff has passed."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100, help="Most mails to try in this run.")

    def handle(self, *args, limit: int, **options):
        counts = deliver_pending(limit=limit)
        if options["verbosity"] > 0:
            self.stdout.write(f"e-mail: {counts['sent']} sent, {counts['failed']} failed, {counts['skipped']} skipped")
