from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.files.models import CharityFile
from apps.tasks.models import Notification
from apps.tenants.models import Membership


class Command(BaseCommand):
    help = "Notify uploaders/owners about files whose validity expires within 30 days (at most once a week per file)."

    def handle(self, *args, **options):
        horizon = timezone.localdate() + timedelta(days=30)
        week_ago = timezone.now() - timedelta(days=7)
        created = 0

        expiring = CharityFile.objects.filter(
            is_deleted=False, expires_at__isnull=False, expires_at__lte=horizon, charity__is_active=True
        ).select_related("charity")
        for f in expiring:
            for membership in self._recipients(f):
                already_sent = Notification.objects.filter(
                    charity=f.charity,
                    recipient=membership.user,
                    type=Notification.Type.FILE_EXPIRING,
                    payload__file_id=str(f.id),
                    created_at__gte=week_ago,
                ).exists()
                if already_sent:
                    continue
                Notification.objects.create(
                    charity=f.charity,
                    recipient=membership.user,
                    type=Notification.Type.FILE_EXPIRING,
                    payload={"file_id": str(f.id), "file_name": f.name, "expires_at": f.expires_at.isoformat()},
                )
                created += 1

        self.stdout.write(f"Created {created} expiry notifications")

    def _recipients(self, f: CharityFile) -> list[Membership]:
        """The uploader while still a member, otherwise the owners: the note names the file, so nobody who left the
        organization gets it."""
        active = Membership.objects.filter(charity=f.charity, status=Membership.Status.ACTIVE).select_related("user")
        uploader = list(active.filter(user=f.uploaded_by_id)) if f.uploaded_by_id else []
        return uploader or list(active.filter(is_owner=True))
