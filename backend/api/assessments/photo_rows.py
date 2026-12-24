"""A photographed household assessment form (the photo import) → the assessment table import's
own steps.

The approved draft becomes a sheet in the table import's shape (one column per import field, named by its key): row 2
carries the household's answers, every further row one person of the roster, all under one household reference. It
goes through `importing.preview_sync` (the dry run: household matching, roster, `AssessmentIn` validation, the
consent warning for special-category values) and `importing.commit_sync` (the round's lock, `save_assessment_sync`
with source "import", the round's code, an `AssessmentImport` batch that rolls back). The approver's own permissions
decide, exactly as for a spreadsheet.

The household reference is the form's own number when the paper has one (an existing household's code attaches the
assessment to that household, the importer's rule), else `PHOTO-<draft>`: it is kept as the assessment's legacy code,
so the same draft can never be imported twice into a round.
"""

import csv
import io

from api.table_import.values import normalize_phone
from apps.common.spreadsheet import safe_row

from . import import_fields as spec
from . import importing
from .access import Viewer

COLUMNS: tuple[str, ...] = tuple(field.key for field in spec.FIELDS)
FILE_NAME = "fotograftan-form.csv"
HOUSEHOLD_ROW = 2
# Row `FIRST_MEMBER_ROW + i` is the roster's i-th person.
FIRST_MEMBER_ROW = 3


def household_ref(household: dict[str, str], draft_id) -> str:
    written = (household.get("household_ref") or "").strip()
    return written[:100] if written else f"PHOTO-{str(draft_id).replace('-', '')[:8].upper()}"


def _phone(value: str) -> str:
    """A readable number as the cleaner writes it, without spaces (`safe_row` would mark "+90 555…" as text)."""
    try:
        return (normalize_phone(value) or "").replace(" ", "") or value
    except ValueError:
        return value


def table_bytes(household: dict[str, str], members: list[dict[str, str]], ref: str) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(safe_row(COLUMNS))
    first = {**{k: v for k, v in household.items() if k not in spec.MEMBER_KEYS}, "household_ref": ref}
    if first.get("phone"):
        first["phone"] = _phone(first["phone"])
    writer.writerow(safe_row([first.get(key, "") for key in COLUMNS]))
    for member in members:
        row = {**{k: v for k, v in member.items() if k in spec.MEMBER_KEYS}, "household_ref": ref}
        writer.writerow(safe_row([row.get(key, "") for key in COLUMNS]))
    return buffer.getvalue().encode("utf-8")


def preview(charity, viewer: Viewer, round_id, household: dict, members: list[dict], ref: str) -> dict:
    """The table import's dry-run preview of the form (writes nothing)."""
    return importing.preview_sync(
        charity, viewer, table_bytes(household, members, ref), FILE_NAME, list(COLUMNS), round_id
    )


def commit(charity, user, viewer: Viewer, round_id, household: dict, members: list[dict], ref: str) -> dict:
    """The table import's real commit: one assessment in the round, an `AssessmentImport` batch."""
    content = table_bytes(household, members, ref)
    return importing.commit_sync(charity, user, viewer, content, FILE_NAME, list(COLUMNS), round_id, False)
