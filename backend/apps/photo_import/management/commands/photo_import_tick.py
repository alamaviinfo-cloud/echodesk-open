from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Photo import: read queued drafts with the AI model, one at a time (rights, switch and the monthly caps "
        "checked again). With --retention: unapproved drafts past the retention period go with a "
        "destruction record, and approved drafts whose import was rolled back lose their source scans. Idempotent."
    )

    def add_arguments(self, parser):
        parser.add_argument("--retention", action="store_true", help="Run the retention purge instead of reading.")

    def handle(self, *args, **options):
        # api.auth and api.dependencies import each other; api.main loads auth first, so must we.
        import api.auth  # noqa: F401
        from api.photo_import import tick

        result = tick.run_retention() if options["retention"] else tick.run_reads()
        self.stdout.write(", ".join(f"{key}={value}" for key, value in result.items()) or "nothing to do")
