from django.core.management.base import BaseCommand
from django.db import transaction

from apps.rbac.models import Permission, PermissionCategory

PERMISSIONS = {
    "Organization": {
        "sort_order": 0,
        "permissions": [
            ("charity.view", "View organization settings"),
            ("charity.edit", "Edit organization settings"),
        ],
    },
    "Member Management": {
        "sort_order": 1,
        "permissions": [
            ("members.view", "View members"),
            ("members.invite", "Invite members"),
            ("members.manage", "Manage members (activate/suspend)"),
            ("members.remove", "Remove members"),
        ],
    },
    "Role Management": {
        "sort_order": 2,
        "permissions": [
            ("roles.view", "View roles"),
            ("roles.create", "Create roles"),
            ("roles.edit", "Edit roles and permissions"),
            ("roles.delete", "Delete roles"),
            ("roles.assign", "Assign roles to members"),
        ],
    },
    "Team Management": {
        "sort_order": 3,
        "permissions": [
            ("teams.view", "View teams"),
            ("teams.create", "Create teams"),
            ("teams.edit", "Edit teams"),
            ("teams.delete", "Delete teams (non-system only)"),
            ("teams.assign_members", "Add/remove members from teams"),
        ],
    },
    "Beneficiary Management": {
        "sort_order": 4,
        "permissions": [
            ("beneficiaries.view", "View beneficiaries and households"),
            ("beneficiaries.create", "Create beneficiaries and households"),
            ("beneficiaries.edit", "Edit beneficiaries and households"),
            ("beneficiaries.delete", "Delete beneficiaries and households"),
            ("beneficiaries.import", "Bulk import beneficiaries"),
            ("beneficiaries.export", "Export beneficiary registry"),
            ("beneficiaries.distribute", "Record aid distributions and signatures"),
            ("beneficiaries.feedback", "Manage beneficiary feedback / complaints"),
            ("beneficiaries.view_sensitive", "See sensitive fields (ID number, notes)"),
            ("beneficiaries.change_status", "Change beneficiary status (verify, serve, archive, restore)"),
        ],
    },
    "Assessments": {
        "sort_order": 5,
        "permissions": [
            ("assessments.view", "See household assessments, rounds and the needs map (sensitive fields hidden)"),
            ("assessments.collect", "Fill household assessments in the field or the office (new versions)"),
            ("assessments.manage", "Manage assessment rounds and targets, import from a table and roll back, delete"),
            ("assessments.view_sensitive", "See sensitive assessment fields (head of household, roster, income)"),
            # Special-category groups (apps/assessments/sensitive.py), each for a narrow group; not in the Admin role.
            (
                "assessments.view_identity",
                "See migration and legal status of assessments, reveal the document number; every open is logged",
            ),
            ("assessments.view_health", "See health and functioning (Washington Group) answers of assessments; logged"),
            ("assessments.view_protection", "See the protection concern flag of assessments and filter by it; logged"),
            ("assessments.export_sensitive", "Export assessments with sensitive columns (with a reason; logged)"),
        ],
    },
    # No codename here ends in ".view", so the Manager role never gets a child's file on its own. Identity, health and
    # protection are not in the Admin role either.
    "Child files": {
        "sort_order": 6,
        "permissions": [
            (
                "orphans.program",
                "See the child programme: the list and the files (identity, health and document files stay hidden)",
            ),
            ("orphans.edit", "Open and edit every child file: care, education, documents, images, consents"),
            ("orphans.edit_assigned", "Edit only the child files one is the responsible field worker of"),
            (
                "orphans.identity",
                "Open identity fields and document files (ID numbers, nationality, birthplace); "
                "asks for the password or 2FA again, every open is logged",
            ),
            ("orphans.health", "See children's health fields (every open is logged)"),
            ("orphans.decide", "Change a child file's programme status (accept, refuse, suspend, exit)"),
            ("orphans.protection", "Protection officer: protection concern records of children"),
            ("orphans.settings", "Child programme settings and the access log"),
            ("orphans.import", "Import children and child files from a spreadsheet and roll an import back"),
            ("orphans.export", "Export the child list (safe fields; identity only with orphans.identity and a reason)"),
        ],
    },
    "Surveys": {
        "sort_order": 7,
        "permissions": [
            ("surveys.view", "See surveys, their results and responses (sensitive answers hidden)"),
            ("surveys.manage", "Build, distribute, open/close and delete surveys; relink, delete and export responses"),
            ("surveys.collect", "Collect field responses for the surveys one is assigned to (enumerator)"),
            ("surveys.view_sensitive", "See answers to survey questions marked sensitive"),
        ],
    },
    "Volunteer Management": {
        "sort_order": 8,
        "permissions": [
            ("volunteers.view", "View volunteers"),
            ("volunteers.create", "Create volunteers"),
            ("volunteers.edit", "Edit volunteers"),
            ("volunteers.delete", "Delete volunteers"),
            ("volunteers.export", "Export volunteer registry as CSV"),
            ("volunteers.view_risk", "View Risk status volunteers (coordinator-only)"),
            ("volunteers.view_sensitive", "See sensitive fields (ID/health/internal notes)"),
            ("volunteers.change_status", "Change volunteer status (transitions and auto-refresh)"),
            ("volunteers.manage_documents", "Upload/delete volunteer photo, certifications, documents"),
            ("volunteers.import", "Bulk import volunteers from Excel/CSV"),
            ("volunteers.verify_dob", "Verify a volunteer's date of birth from an ID"),
        ],
    },
    "Task Management": {
        "sort_order": 9,
        "permissions": [
            ("tasks.view", "View task boards and tasks"),
            ("tasks.manage", "Create/edit/complete tasks, sections, comments"),
            ("tasks.delete", "Delete tasks"),
            ("tasks.manage_boards", "Create/edit/archive task boards and labels"),
        ],
    },
    "File Management": {
        "sort_order": 10,
        "permissions": [
            ("files.view", "View the file registry"),
            ("files.upload", "Upload files"),
            ("files.edit", "Edit file details (name, tags, expiry, context)"),
            ("files.delete", "Delete files"),
            ("files.view_sensitive", "See files marked as sensitive"),
        ],
    },
    "Automatic Notifications": {
        "sort_order": 11,
        "permissions": [
            ("autonotify.view", "See automatic notification rules, previews, settings and the send log"),
            # Owner/Admin (not Manager): these mails speak for the organization to people outside it.
            (
                "autonotify.manage",
                "Turn automatic notifications on/off, change their timing, channels and texts "
                "(also for one record), send a test to oneself, change quiet hours and the daily cap",
            ),
        ],
    },
    "Change History": {
        "sort_order": 12,
        "permissions": [
            (
                "history.view_all",
                "See the whole organization's change history (everyone sees their own and each record's)",
            ),
            ("history.revert", "Undo anyone's changes (everyone can undo their own where they may edit)"),
        ],
    },
}


class Command(BaseCommand):
    help = "Seed all permission categories and permissions"

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"Seeded {seed()} new permissions"))


def seed() -> int:
    """Create the missing categories and permissions; rows that exist are left as they are. Returns how many
    permissions it created."""
    with transaction.atomic():
        categories = {category.name: category for category in PermissionCategory.objects.filter(name__in=PERMISSIONS)}
        new_categories = [
            PermissionCategory(name=name, sort_order=config["sort_order"])
            for name, config in PERMISSIONS.items()
            if name not in categories
        ]
        PermissionCategory.objects.bulk_create(new_categories)
        categories.update((category.name, category) for category in new_categories)

        existing = set(Permission.objects.values_list("codename", flat=True))
        new_permissions = [
            Permission(codename=codename, name=name, category=categories[category_name])
            for category_name, config in PERMISSIONS.items()
            for codename, name in config["permissions"]
            if codename not in existing
        ]
        Permission.objects.bulk_create(new_permissions)
    return len(new_permissions)
