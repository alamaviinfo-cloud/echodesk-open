"""Reading an uploaded table: file kinds, the header row, cleaning, column mapping and whose sample cells are hidden."""

import io
import json
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
from asgiref.sync import sync_to_async
from openpyxl import Workbook

from api.assessments import importing as assessments
from api.table_import import reader, values
from api.table_import.mapping import auto_map, check_mapping, resolve_mapping
from api.table_import.reader import Table
from api.volunteers import import_fields
from tests.conftest import auth_headers
from tests.people import member_with, switch_modules, unlock_orphans

FIELDS = import_fields.FIELDS


def _xlsx(header: list, rows: list[list]) -> bytes:
    workbook = Workbook()
    for row in [header, *rows]:
        workbook.active.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


# ── reading a file ──


def test_a_semicolon_csv_in_a_turkish_encoding_with_a_title_row():
    text = "Gönüllü listesi;;\nAd;Soyad;Şehir\nDeneme;Örnek;İzmir\n;;\nÇağrı;Örnek;Muğla\n"
    table = reader.read_table(text.encode("cp1254"), "list.csv")
    assert table.header == ["Ad", "Soyad", "Şehir"]
    # Row numbers as the spreadsheet shows them; the empty row is left out.
    assert table.rows == [(3, ["Deneme", "Örnek", "İzmir"]), (5, ["Çağrı", "Örnek", "Muğla"])]


def test_an_xlsx_gives_dates_and_numeric_phones_as_text():
    content = _xlsx(["Name", "Born", "Phone", "Hours"], [["Sample", datetime(1990, 4, 12), 5550000001, 4.0]])
    assert reader.read_table(content, "x.xlsx").rows == [(2, ["Sample", "1990-04-12", "5550000001", "4"])]


def test_html_and_xml_tables_saved_as_xls_are_read():
    html = b"<html><table><tr><th>Name</th><th>City</th></tr><tr><td>A</td><td>B</td></tr></table></html>"
    assert reader.read_table(html, "report.xls").rows == [(2, ["A", "B"])]
    xml = (
        b'<?xml version="1.0"?><Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" '
        b'xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet ss:Name="S"><Table>'
        b'<Row><Cell><Data ss:Type="String">Name</Data></Cell><Cell><Data ss:Type="String">Born</Data></Cell></Row>'
        b'<Row><Cell><Data ss:Type="String">A</Data></Cell>'
        b'<Cell><Data ss:Type="DateTime">1990-04-12T00:00:00.000</Data></Cell></Row>'
        b"</Table></Worksheet></Workbook>"
    )
    assert reader.read_table(xml, "report.xls").rows == [(2, ["A", "1990-04-12"])]


def test_an_xml_table_with_entities_is_refused():
    """Entity expansion ("billion laughs") never runs: the parser refuses a document that declares entities."""
    xml = (
        b'<?xml version="1.0"?><!DOCTYPE w [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]>'
        b'<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"><Worksheet><Table><Row><Cell>'
        b"<Data>&b;</Data></Cell></Row></Table></Worksheet></Workbook>"
    )
    with pytest.raises(reader.TableError, match="unreadable_file"):
        reader.read_table(xml, "report.xls")


@pytest.mark.parametrize(
    ("content", "name", "code"),
    [
        (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100, "old.xls", "xls_binary"),
        (b"not a workbook", "broken.xlsx", "unreadable_file"),
        (b"PK\x03\x04 broken zip", "broken.xlsx", "unreadable_file"),
        (b"%PDF-1.4", "list.pdf", "unsupported_file"),
        (b"   ", "empty.csv", "empty_file"),
        (b"x" * (reader.MAX_UPLOAD_BYTES + 1), "large.csv", "file_too_large"),
    ],
)
def test_files_that_cannot_be_imported_say_why(content, name, code):
    with pytest.raises(reader.TableError, match=code):
        reader.read_table(content, name)


def test_the_number_of_rows_is_bounded():
    rows = "a,b\n" * (reader.MAX_DATA_ROWS + 1)
    with pytest.raises(reader.TableError, match="too_many_rows"):
        reader.read_table(b"Name,City\n" + rows.encode(), "many.csv")


# ── cleaning ──


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12.04.1990", date(1990, 4, 12)),
        ("12/04/1990", date(1990, 4, 12)),
        ("4-12-90", date(1990, 12, 4)),
        ("1990-04-12 00:00", date(1990, 4, 12)),
        ("12 Nisan 1990", date(1990, 4, 12)),
        ("12/31/1990", date(1990, 12, 31)),  # month first only when day first is impossible
        ("31045", date(1984, 12, 29)),  # a spreadsheet's day number
        ("", None),
    ],
)
def test_dates_are_read_day_first(text, expected):
    assert values.parse_date(text, today=date(2026, 10, 21)) == expected


@pytest.mark.parametrize("text", ["last year", "1990", "32.13.1990"])
def test_an_unreadable_date_is_refused_not_guessed(text):
    with pytest.raises(ValueError):
        values.parse_date(text)


def test_phone_numbers_become_one_form():
    for text in ("0555 000 00 01", "5550000001", "+90 (555) 000-0001", "0090 555 000 0001", "905550000001"):
        assert values.normalize_phone(text) == "+90 555 000 00 01"
    assert values.normalize_phone("+49 30 0000001") == "+49300000001"
    with pytest.raises(ValueError):
        values.normalize_phone("123")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("6.500", "6500"), ("6,500", "6500"), ("6 500", "6500"), ("6.500,50", "6500.50"), ("6,500.50", "6500.50"),
        ("1.234.567", "1234567"), ("1,234,567.8", "1234567.8"), ("6.5", "6.5"), ("6,5", "6.5"), ("6500,50", "6500.50"),
        ("6500.00", "6500"), ("6500", "6500"), ("0.500", "0.5"), ("-6.500", "-6500"),
    ],
)  # fmt: skip
def test_amounts_are_read_with_either_separator(text, expected):
    assert values.parse_amount(text) == Decimal(expected)


@pytest.mark.parametrize(
    "text", ["6500.500", "65.00.0", "6.500.50", "6,500,50", "6.500,500.1", "1.2345,6", "a lot", "NaN", "6e3", "."]
)
def test_an_amount_grouped_in_no_known_way_is_refused_not_guessed(text):
    with pytest.raises(ValueError):
        values.parse_amount(text)


def test_a_number_cell_keeps_its_own_decimal_point():
    """412.125 calculated in a sheet is a number, not thousands."""
    [(_, cells)] = reader.read_table(_xlsx(["Household code", "Rent"], [["A-1", 412.125]]), "a.xlsx").rows
    assert assessments._parse("monthly_rent", cells[1]) == Decimal("412.125")
    assert assessments._parse("monthly_rent", "412.125") == Decimal(412125)


def test_names_lists_and_the_id_checksum():
    assert values.tidy_name("DENEME IŞIK İLHAN") == "Deneme Işık İlhan"
    assert values.tidy_name("McExample") == "McExample"
    assert values.split_full_name("Sample Middle Person") == ("Sample Middle", "Person")
    assert values.split_full_name("PERSON, Sample") == ("Sample", "Person")
    assert values.split_list("First aid, Photo; driving\nCook, first AID") == ["First aid", "Photo", "driving", "Cook"]
    # The published example of a number whose check digits fit; the second one's do not.
    assert values.is_valid_tc_kimlik("10000000146") and not values.is_valid_tc_kimlik("12345678901")


# ── mapping ──


def test_headers_find_their_fields_in_turkish_and_english():
    header = ["Adı", "Soyadı", "E-Posta Adresi", "Telefonu", "D. Tarihi", "Becerileri", "Beceri 2", "Medeni durumu",
              "Acil durumda aranacak kişinin adı", "First name", "Email", "Gender", "?"]  # fmt: skip
    assert auto_map(header, FIELDS) == [
        "first_name",
        "last_name",
        "email",
        "phone",
        "date_of_birth",
        "skills",
        "skills",
        None,
        "emergency_contact_name",
        None,
        None,
        "gender",
        None,
    ]  # fmt: skip  (a single-value field is given to its first column only)


def test_a_bilingual_header_counts_only_when_both_sides_agree():
    header = ["Ad Soyad / Full name", "E-posta / Email", "Not / Doğum tarihi", "Notlar / Doğum tarihiniz"]
    assert auto_map(header, FIELDS) == ["full_name", "email", None, None]


def test_a_mapping_sent_by_the_client_is_checked():
    header = ["A", "B"]
    for mapping, code in (
        (["email"], "mapping_mismatch"),
        ("email", "mapping_mismatch"),
        (["email", "password"], "unknown_field"),
        (["email", ["email"]], "unknown_field"),
        (["email", "email"], "duplicate_field"),
    ):
        with pytest.raises(reader.TableError, match=code):
            check_mapping(mapping, header, FIELDS)
    assert check_mapping(["skills", "skills"], header, FIELDS) == ["skills", "skills"]


# ── sample cells ──

ORPHAN_IMPORT = ("orphans.program", "orphans.edit", "orphans.import", "orphans.identity")


@pytest.mark.django_db(transaction=True)
async def test_a_childs_id_column_never_shows_its_cells(client, charity, make_user):
    staff = await sync_to_async(member_with)(charity, make_user, "importer@example.org", *ORPHAN_IMPORT)
    await sync_to_async(switch_modules)(charity, orphans=True)
    await sync_to_async(unlock_orphans)(staff, charity)
    content = _xlsx(["Ad", "Soyad", "Hane kodu", "Kimlik no"], [["Sample", "Child", "A", "TEST-0001"]])
    # Mapped by the guess, and left out by hand: hidden both times.
    for mapping in (None, ["first_name", "last_name", "household_ref", None]):
        response = await client.post(
            f"/api/v1/charities/{charity.id}/orphans/import/preview",
            files={"file": ("list.xlsx", content)},
            data={} if mapping is None else {"mapping": json.dumps(mapping)},
            headers=auth_headers(staff),
        )
        assert response.status_code == 200, response.text
        name, _, _, number = response.json()["columns"]
        assert (name["samples"], name["samples_hidden"], name["auto"]) == (["Sample"], False, True)
        assert (number["samples"], number["samples_hidden"]) == ([], True)
        assert (number["field"], number["auto"]) == (("id_number", True) if mapping is None else (None, False))
        assert "TEST-0001" not in response.text


def test_an_assessments_phone_column_shows_its_cells_only_to_a_sensitive_reader():
    header = ["Hane no", "Telefon", "Bilinmeyen"]
    rows = [(n, [f"OLD-{n}", "" if n == 2 else f"0555 000 00 0{n}", ""]) for n in range(2, 7)]
    chosen, guessed = resolve_mapping(None, header, assessments.spec.FIELDS)
    plan = SimpleNamespace(table=Table(header=header, rows=rows), mapping=chosen, guessed=guessed)

    _, phone, unknown = assessments._columns(plan, SimpleNamespace(sensitive=False))
    assert (phone["field"], phone["samples"], phone["samples_hidden"]) == ("phone", [], True)
    assert (unknown["field"], unknown["auto"], unknown["samples_hidden"]) == (None, False, False)
    _, phone, _ = assessments._columns(plan, SimpleNamespace(sensitive=True))
    # The first three filled cells.
    assert phone["samples"] == ["0555 000 00 03", "0555 000 00 04", "0555 000 00 05"]
    assert phone["samples_hidden"] is False
