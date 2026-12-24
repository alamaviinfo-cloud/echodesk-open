from django.core.management.base import BaseCommand

from apps.notifications.digest import send_due


class Command(BaseCommand):
    help = "E-mail people how many unread bells wait in the groups they chose (safe to run again)."

    def handle(self, *args, **options):
        self.stdout.write(f"Queued {send_due()} notification digests")
