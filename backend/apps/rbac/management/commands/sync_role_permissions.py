from django.core.management.base import BaseCommand

from apps.rbac.services import RBACService
from apps.tenants.models import Charity


class Command(BaseCommand):
    help = (
        "Re-apply the system role permission templates to every organization. Run after seed_permissions so the "
        "Owner/Admin/Manager/Member/Staff roles pick up new permissions. It replaces what those roles hold: "
        "an organization's own changes belong in its own roles. Idempotent."
    )

    def handle(self, *args, **options):
        organizations = roles = 0
        for charity in Charity.objects.all():
            roles += RBACService.sync_system_role_permissions(charity)
            organizations += 1
        self.stdout.write(self.style.SUCCESS(f"Synced {roles} system roles of {organizations} organizations."))
