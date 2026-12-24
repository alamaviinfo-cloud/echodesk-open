"""Formula-injection guard for every xlsx / csv export (CSV injection, OWASP).

User-controlled text (names, addresses, notes…)
ends up in exported spreadsheets. A string starting with ``=`` is stored by
openpyxl as a live formula, and a CSV cell starting with ``= + - @`` (or a tab /
carriage return) is evaluated by Excel / LibreOffice. Every exporter goes
through this module:

- xlsx: build the workbook as usual, then write it with :func:`save_workbook`.
  No export writes formulas on purpose, so every formula cell is turned back
  into plain text (the value is kept as typed, nothing is prefixed).
- csv: pass each row through :func:`safe_row` (or a value through
  :func:`safe_cell`), which prefixes a ``'`` to risky text.
"""

import re

DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")
# Plain numbers ("-150.00", "+5", "1.234,50") stay numbers: they are not formulas.
_NUMBER = re.compile(r"^[+-]?\d[\d.,]*$")


def safe_cell(value):
    """Return ``value`` safe for a csv cell; non-strings are returned unchanged."""
    if not isinstance(value, str) or not value:
        return value
    if value.startswith(DANGEROUS_PREFIXES) and not _NUMBER.match(value):
        return "'" + value
    return value


def safe_row(values) -> list:
    return [safe_cell(v) for v in values]


def neutralize_workbook(workbook) -> None:
    """Turn every formula cell of an openpyxl workbook into a text cell."""
    for sheet in workbook.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type == "f":
                    cell.data_type = "s"


def save_workbook(workbook, target) -> None:
    """Neutralize formulas, then ``workbook.save(target)``."""
    neutralize_workbook(workbook)
    workbook.save(target)
