"""A downloadable .xlsx import template: headers, example rows and a notes sheet."""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from apps.common.spreadsheet import save_workbook

_HEADER_FILL = PatternFill("solid", fgColor="E2E8F0")
_EXAMPLE_FONT = Font(color="64748B", italic=True)


def build_template(
    *,
    sheet_title: str,
    headers: list[str],
    examples: list[list[str]],
    notes_title: str,
    notes: list[tuple[str, str]],
    notes_header: tuple[str, str] = ("Column", "Description"),
) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_title[:31]
    sheet.append(headers)
    for example in examples:
        sheet.append(example)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = _HEADER_FILL
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = _EXAMPLE_FONT
            # Text cells, so Excel keeps "0555…" and "12.04.1990" as typed.
            cell.number_format = "@"
    for index, header in enumerate(headers, start=1):
        widest = max([len(header), *(len(row[index - 1]) for row in examples if index <= len(row))])
        sheet.column_dimensions[sheet.cell(row=1, column=index).column_letter].width = min(max(widest + 2, 12), 40)
    sheet.freeze_panes = "A2"

    notes_sheet = workbook.create_sheet(notes_title[:31])
    notes_sheet.append(list(notes_header))
    for cell in notes_sheet[1]:
        cell.font = Font(bold=True)
        cell.fill = _HEADER_FILL
    for column, text in notes:
        notes_sheet.append([column, text])
    notes_sheet.column_dimensions["A"].width = 24
    notes_sheet.column_dimensions["B"].width = 90
    for row in notes_sheet.iter_rows(min_row=2):
        row[1].alignment = Alignment(wrap_text=True, vertical="top")

    buffer = io.BytesIO()
    save_workbook(workbook, buffer)
    return buffer.getvalue()
