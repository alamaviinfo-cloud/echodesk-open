"""CSV / XLSX export of a filtered assessment list (through `apps/common/spreadsheet`).

By default only normal-level columns go out: no head of household, roster, income, observation, migration,
legal status or health. With `include_sensitive` (needs `assessments.export_sensitive` and a reason) the
sensitive columns join, and a special-category group's columns too when the person also holds that group's
permission (`assessments.view_identity|health|protection`); the document number never leaves. Every such export
is written to `AssessmentAccessLog` with the groups it carried, and so is an export narrowed by the protection flag
(it names every row with a concern, so it also needs a reason)."""

import csv
import io

from openpyxl import Workbook

from apps.assessments.models import AssessmentAccessLog, HouseholdAssessment
from apps.assessments.sensitive import SENSITIVE_FIELDS, SPECIAL_GROUPS
from apps.common.spreadsheet import safe_row, save_workbook

from .access import Viewer
from .services import DATA_FIELDS, log_access

_NEVER = {"document_number", "consent_signature", "latitude", "longitude", "gps_accuracy"}
_BASE = ("code", "version", "round", "household_code", "community", "source", "legacy_code")


def exported_groups(viewer: Viewer, include_sensitive: bool) -> list[str]:
    """The special-category groups whose columns join: only with sensitive columns, and only those the person sees."""
    return [group for group in SPECIAL_GROUPS if include_sensitive and viewer.sees(group)]


def columns_for(viewer: Viewer, include_sensitive: bool) -> list[str]:
    left_out = {name for group, fields in SPECIAL_GROUPS.items() for name in fields} - {
        name for group in exported_groups(viewer, include_sensitive) for name in SPECIAL_GROUPS[group]
    }
    columns = list(_BASE)
    for name in DATA_FIELDS:
        if name in _NEVER or name in left_out:
            continue
        if name in SENSITIVE_FIELDS and not include_sensitive:
            continue
        columns.append(name)
    return columns


def _cell(value):
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return ""
    return value if isinstance(value, int | float) else str(value)


def _row(a: HouseholdAssessment, columns: list[str]) -> list:
    special = {
        "round": a.round.code_prefix,
        "household_code": a.household.code,
        "community": a.household.community,
    }
    return [_cell(special[c] if c in special else getattr(a, c)) for c in columns]


def export_sync(
    charity,
    viewer: Viewer,
    rows: list[HouseholdAssessment],
    fmt: str,
    include_sensitive: bool,
    reason: str,
    *,
    protection_filtered: bool = False,
):
    columns = columns_for(viewer, include_sensitive)
    if include_sensitive:
        log_access(
            charity, viewer, AssessmentAccessLog.Action.EXPORT_SENSITIVE,
            groups=exported_groups(viewer, include_sensitive), row_count=len(rows), reason=reason,
        )  # fmt: skip
    if protection_filtered:
        log_access(
            charity, viewer, AssessmentAccessLog.Action.FILTER_PROTECTION, groups=["protection"],
            row_count=len(rows), reason=reason,
        )  # fmt: skip
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(safe_row(columns))
        for a in rows:
            writer.writerow(safe_row(_row(a, columns)))
        return buffer.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", "csv"
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Assessments"
    sheet.append(columns)
    for a in rows:
        sheet.append(_row(a, columns))
    if include_sensitive:
        members = workbook.create_sheet("Household members")
        member_columns = [
            "code",
            "given_name",
            "family_name",
            "birth_year",
            "gender",
            "relation",
            "school_work",
            "needs",
        ]
        members.append(member_columns)
        for a in rows:
            for m in a.members.all():
                members.append([_cell(a.code if c == "code" else getattr(m, c)) for c in member_columns])
    buffer = io.BytesIO()
    save_workbook(workbook, buffer)
    return buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"
