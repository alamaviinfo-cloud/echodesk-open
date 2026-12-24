"""The orphan list as a spreadsheet (`orphans.export`).

Safe fields only by default: no identity, health, origin or care contact. The organization's own fields follow the fixed
columns; a sensitive one only with the identity columns. Adding the identity columns needs `orphans.identity` and a
reason. Every export is written to the access log: one row for a list of safe fields, one row per file (with the reason)
when the identity columns are in it.
"""

import io

from openpyxl import Workbook

from apps.common.spreadsheet import save_workbook
from apps.orphans import custom_fields as cf
from apps.orphans import stepup
from apps.orphans.models import OrphanAccessLog

from .access import OrphanAccess
from .common import file_qs
from .files import _log_access, _refuse, know_ages, view_for

HEADERS = (
    "System file number",
    "Old code",
    "First name",
    "Last name",
    "Gender",
    "Age",
    "Age estimated",
    "Category",
    "Program status",
    "Waiting list since",
    "Household code",
    "Intake date",
    "Next visit",
    "Planned exit",
    "Responsible worker",
)
IDENTITY_HEADERS = ("ID document", "ID number", "Nationality", "Birthplace", "Name in own script")


def _household_values(charity) -> dict:
    from apps.orphans.models import OrphanHouseholdValues

    return dict(OrphanHouseholdValues.objects.filter(charity=charity).values_list("household_id", "values"))


def export_sync(charity, access: OrphanAccess, *, include_identity: bool, reason: str) -> bytes:
    access.require("export")
    access.require_full()
    if include_identity:
        access.require_identity()
        if len(reason.strip()) < 5:
            _refuse("error.orphans.export_reason_required")
    view = view_for(charity, access)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Child files"
    # The organization's fields after the fixed ones; a sensitive one only beside the identity columns.
    custom = [d for d in cf.definitions(charity.id) if include_identity or not d.sensitive]
    sheet.append([*HEADERS, *(IDENTITY_HEADERS if include_identity else ()), *(d.label for d in custom)])
    households = _household_values(charity) if any(d.target == cf.HOUSEHOLD for d in custom) else {}
    qs = file_qs(charity).order_by("file_number")
    if include_identity:
        qs = qs.select_related("identity")
    rows = list(qs)
    know_ages(view, [orphan.child for orphan in rows])
    for orphan in rows:
        child = orphan.child
        age = view.age(child)
        row = [
            orphan.file_number,
            orphan.legacy_code,
            child.first_name,
            child.last_name,
            child.gender,
            age["age"],
            "yes" if age["age_estimated"] else "",
            orphan.orphan_class,
            orphan.status,
            orphan.waiting_since,
            orphan.household.code,
            orphan.intake_date,
            orphan.next_visit_date,
            orphan.planned_exit_date,
            orphan.responsible_worker.full_name if orphan.responsible_worker else "",
        ]
        if include_identity:
            identity = getattr(orphan, "identity", None)
            row += [
                getattr(identity, name, "") if identity else ""
                for name in ("id_document_type", "id_number", "nationality", "birthplace", "name_native")
            ]
            _log_access(charity, access, orphan, OrphanAccessLog.Action.EXPORT_IDENTITY, reason.strip())
        for definition in custom:
            store = (
                households.get(orphan.household_id, {})
                if definition.target == cf.HOUSEHOLD
                else orphan.custom_values or {}
            )
            row.append(cf.display(definition, store.get(definition.key)))
        sheet.append(row)
    if not include_identity:
        stepup.log_file(charity, access.user_id, None, OrphanAccessLog.Action.EXPORT, f"rows={sheet.max_row - 1}")
    buffer = io.BytesIO()
    save_workbook(workbook, buffer)
    return buffer.getvalue()
