from django.core.management.base import BaseCommand

from apps.tasks.reminders import send_due_reminders


class Command(BaseCommand):
    help = "Ring the bell for tasks that are due soon, due today or overdue (safe to run again)."

    def handle(self, *args, **options):
        self.stdout.write(f"Sent {send_due_reminders()} task reminders")
