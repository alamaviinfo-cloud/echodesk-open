"""Text people type must never become a live formula in an exported spreadsheet (`apps.common.spreadsheet`)."""

import csv
import io
import pathlib
import re

import pytest
from asgiref.sync import sync_to_async
from openpyxl import Workbook, load_workbook

from apps.beneficiaries.models import Beneficiary
from apps.common.spreadsheet import safe_cell, safe_row, save_workbook
from apps.volunteers.models import Volunteer
from tests.conftest import auth_headers
from tests.people import switch_modules

PAYLOAD = '=HYPERLINK("https://phishing.example.org","Details")'


def test_risky_text_is_prefixed_and_plain_values_are_left_alone():
    assert safe_cell(PAYLOAD) == "'" + PAYLOAD
    assert safe_cell("@SUM(A1)") == "'@SUM(A1)"
    assert safe_cell("+90 555 000 00 01") == "'+90 555 000 00 01"
    assert safe_cell("\tcmd") == "'\tcmd"
    assert safe_cell("\r=cmd") == "'\r=cmd"
    assert safe_cell("-1+cmd|' /C calc'!A0") == "'-1+cmd|' /C calc'!A0"
    assert safe_cell("-150.00") == "-150.00"  # a number, not a formula
    assert safe_cell("Noor") == "Noor"
    assert safe_cell(12) == 12 and safe_cell(None) is None
    assert safe_row(["=1+1", "ok"]) == ["'=1+1", "ok"]


def test_a_saved_workbook_stores_formulas_as_text():
    book = Workbook()
    book.active.append(["Name", PAYLOAD])
    buffer = io.BytesIO()
    save_workbook(book, buffer)
    cell = load_workbook(io.BytesIO(buffer.getvalue())).active.cell(row=1, column=2)
    assert cell.data_type == "s" and cell.value == PAYLOAD


def test_every_exporter_uses_the_shared_guard():
    """No module writes a workbook or a csv row without going through `apps.common.spreadsheet`."""
    root = pathlib.Path(__file__).resolve().parent.parent
    offenders = []
    for path in [*root.joinpath("api").rglob("*.py"), *root.joinpath("apps").rglob("*.py")]:
        if path.name == "spreadsheet.py" or "migrations" in path.parts:
            continue
        text = path.read_text(encoding="utf-8")
        if "Workbook()" in text and "save_workbook(" not in text:
            offenders.append(f"{path.relative_to(root)}: no save_workbook")
        if re.search(r"\b(workbook|book|wb)\.save\(", text):
            offenders.append(f"{path.relative_to(root)}: workbook.save")
        if re.search(r"\.writerows?\((?!\s*safe_row\()", text):
            offenders.append(f"{path.relative_to(root)}: writerow")
    assert offenders == []


@pytest.mark.django_db(transaction=True)
async def test_exported_people_carry_no_formula(client, charity, owner_user):
    await sync_to_async(switch_modules)(charity, volunteers=True)
    await Beneficiary.objects.acreate(charity=charity, code="P-1", first_name=PAYLOAD, last_name="Example")
    await Volunteer.objects.acreate(
        charity=charity, code="V-1", first_name=PAYLOAD, last_name="Example", email="v@example.org"
    )
    headers, base = auth_headers(owner_user), f"/api/v1/charities/{charity.id}"

    for path in ("/beneficiaries/export.csv", "/volunteers/export.csv"):
        export = await client.get(base + path, headers=headers)
        assert export.status_code == 200, export.text
        cells = [cell for row in csv.reader(io.StringIO(export.content.decode("utf-8-sig"))) for cell in row]
        assert "'" + PAYLOAD in cells and PAYLOAD not in cells, path

    export = await client.get(f"{base}/beneficiaries/export.xlsx", headers=headers)
    assert export.status_code == 200
    cells = [c for row in load_workbook(io.BytesIO(export.content)).active.iter_rows() for c in row]
    assert [c.data_type for c in cells if c.value == PAYLOAD] == ["s"]
