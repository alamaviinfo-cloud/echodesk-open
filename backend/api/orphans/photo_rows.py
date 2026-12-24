"""Rows read from a photographed list (the photo import) → the orphan table import's own steps.

A photo draft writes nothing by itself: its approved rows become a sheet in the table import's own shape (one column
per import field, named by its key, one row per child) and go through `importing.preview_sync` (the dry run: row
checks, identity screening, existing households, duplicates) and `importing.commit_sync` (an `OrphanImport` batch:
codes, duplicate guard, legacy codes, the status rule, open items, rollback). The approver's own access decides
what is written, exactly as for a spreadsheet.

Option values read from the paper are option keys (`male`, `uncle_aunt`); the sheet carries a word the importer's own
lookup knows for each, so they are matched by the importer's rule and nothing is mapped twice. Rows go through
`apps.common.spreadsheet.safe_row` like every csv row here (a cell starting with `=` is text).

One value is checked before the sheet is written: a phone number the import's cleaner cannot read (`normalize_phone`
raises for it) is left out of the sheet and reported as the row's `invalid_phone` (`own_problems`).
"""

import csv
import io

from api.table_import.values import normalize_phone
from apps.common.spreadsheet import safe_row

from . import import_fields as spec
from . import importing
from .access import OrphanAccess

COLUMNS: tuple[str, ...] = tuple(field.key for field in spec.FIELDS)
FILE_NAME = "list-from-photos.csv"
# The sheet's first data row (row 1 is the header): row `FIRST_ROW + i` is the draft's i-th child.
FIRST_ROW = 2


def _option_words() -> dict[str, dict[str, str]]:
    """Per choice field: option key → a word of the importer's lookup that means it."""
    words: dict[str, dict[str, str]] = {}
    for key, lookup in importing.CHOICES.items():
        by_value: dict[str, str] = {}
        for word, value in lookup.items():
            by_value.setdefault(value, word)
        words[key] = by_value
    return words


OPTION_WORDS = _option_words()


def _cell(key: str, value: str) -> str:
    """The cell for one read value: a known option key becomes the importer's own word for it; anything else (a date,
    a name, an option written as on the paper) goes as it is and the importer judges it."""
    return OPTION_WORDS.get(key, {}).get(value, value)


PHONE_KEYS = ("household_phone", "caregiver_phone")


def _phone_readable(value: str) -> bool:
    try:
        normalize_phone(value)
    except ValueError:
        return False
    return True


def own_problems(rows: list[dict[str, str]]) -> dict[int, list[dict]]:
    """Row index → problems the sheet cannot carry to the importer (an unreadable phone number)."""
    problems: dict[int, list[dict]] = {}
    for index, row in enumerate(rows):
        for key in PHONE_KEYS:
            if row.get(key) and not _phone_readable(row[key]):
                problems.setdefault(index, []).append({"field": key, "code": "invalid_phone"})
    return problems


def _sheet_row(row: dict[str, str]) -> list[str]:
    cells = []
    for key in COLUMNS:
        value = row.get(key, "")
        if key in PHONE_KEYS and value:
            # The cleaner's own reading, without spaces: `safe_row` leaves "+905550000000" as it is.
            value = normalize_phone(value).replace(" ", "") if _phone_readable(value) else ""
        cells.append(_cell(key, value))
    return cells


def table_bytes(rows: list[dict[str, str]]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(safe_row(COLUMNS))
    for row in rows:
        writer.writerow(safe_row(_sheet_row(row)))
    return buffer.getvalue().encode("utf-8")


def preview(charity, access: OrphanAccess, rows: list[dict[str, str]]) -> dict:
    """The table import's dry-run preview of these rows (writes nothing)."""
    return importing.preview_sync(charity, access, table_bytes(rows), FILE_NAME, list(COLUMNS))


def commit(charity, user, access: OrphanAccess, rows: list[dict[str, str]], *, on_duplicate: str = "skip") -> dict:
    """The table import's real commit of these rows: one `OrphanImport` batch, rolled back like any other."""
    options = {"dry_run": False, "on_duplicate": on_duplicate}
    return importing.commit_sync(charity, user, access, table_bytes(rows), FILE_NAME, list(COLUMNS), options)
