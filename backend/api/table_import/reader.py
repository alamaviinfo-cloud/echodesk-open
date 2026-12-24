"""An uploaded spreadsheet as text cells.

The format is decided by the file's bytes, not only its name: a CSV saved as
".xls", or the HTML / XML tables many web systems export under ".xls", are read
too. Only the binary Excel 97–2003 format needs a re-save as .xlsx (reading it
would need another library).
"""

import csv
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, time
from html.parser import HTMLParser

from defusedxml import ElementTree

from apps.uploads import pipeline

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_DATA_ROWS = 2000
EXTENSIONS = (".xlsx", ".xlsm", ".xls", ".csv", ".tsv", ".txt")
# How far down a title row ("Volunteer list 2026") may push the real header.
_HEADER_SEARCH_ROWS = 10

_ZIP_MAGIC = b"PK\x03\x04"
_OLE2_MAGIC = b"\xd0\xcf\x11\xe0"
_SPREADSHEET_ML = b"urn:schemas-microsoft-com:office:spreadsheet"


# What the shared upload pipeline lets through to an import: spreadsheets and csv, by their bytes.
UPLOAD_POLICY = pipeline.Policy(
    pipeline.SHEETS | pipeline.CSV,
    MAX_UPLOAD_BYTES,
    too_large=("error.import.file_too_large", 413),
    not_allowed=("error.import.unsupported_file", 400),
    empty=("error.import.empty_file", 400),
)


class TableError(Exception):
    """A file that can't be imported; `code` is the API error code."""

    def __init__(self, code: str, status: int = 400):
        super().__init__(code)
        self.code = code
        self.status = status


class NumberCell(str):
    """The text of a cell that holds a number with decimals: its point is a decimal point, whatever follows it."""


@dataclass
class Table:
    header: list[str]
    # (row number as the spreadsheet shows it, cells padded to the header's width)
    rows: list[tuple[int, list[str]]] = field(default_factory=list)


def ensure_importable(content: bytes, filename: str) -> None:
    if len(content) > MAX_UPLOAD_BYTES:
        raise TableError("error.import.file_too_large", 413)
    if not (filename or "").lower().endswith(EXTENSIONS):
        raise TableError("error.import.unsupported_file")
    if not content.strip():
        raise TableError("error.import.empty_file")


def read_table(content: bytes, filename: str) -> Table:
    """The header row and the non-empty data rows of the file's first sheet."""
    ensure_importable(content, filename)
    raw = read_cells(content, filename)
    table = _with_header(raw)
    if not table.header:
        raise TableError("error.import.empty_file")
    if len(table.rows) > MAX_DATA_ROWS:
        raise TableError("error.import.too_many_rows")
    return table


def read_cells(content: bytes, filename: str) -> list[list[str]]:
    """Every row of the first sheet as stripped text cells (no header detection)."""
    kind = _kind(content, filename)
    try:
        if kind == "xlsx":
            return _xlsx_rows(content)
        if kind == "spreadsheet_ml":
            return _spreadsheet_ml_rows(content)
        if kind == "html":
            return _html_rows(_decode(content))
        return _text_rows(_decode(content))
    except TableError:
        raise
    except Exception as exc:  # a corrupt workbook or a binary file under a text name
        raise TableError("error.import.unreadable_file") from exc


def _kind(content: bytes, filename: str) -> str:
    if content.startswith(_ZIP_MAGIC):
        return "xlsx"
    if content.startswith(_OLE2_MAGIC):
        raise TableError("error.import.xls_binary")
    head = content[:4096].lstrip(b"\xef\xbb\xbf\xff\xfe \t\r\n").lower()
    if head.startswith(b"<"):
        if _SPREADSHEET_ML in content[:8192]:
            return "spreadsheet_ml"
        if b"<table" in content.lower():
            return "html"
    if (filename or "").lower().endswith((".xlsx", ".xlsm")):
        raise TableError("error.import.unreadable_file")  # an .xlsx is always a zip
    return "text"


def cell_text(value) -> str:
    """A cell value as the text a person typed: dates as ISO, 5550000001.0 as 5550000001."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, datetime):
        return value.date().isoformat() if value.time() == time(0) else value.isoformat(sep=" ", timespec="minutes")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, time):
        return value.strftime("%H:%M")
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, float):
        return NumberCell(value)
    # Line breaks inside a cell can separate list items ("First aid⏎Photography"), so they stay.
    lines = (" ".join(line.split()) for line in str(value).splitlines())
    return "\n".join(line for line in lines if line)


def _xlsx_rows(content: bytes) -> list[list[str]]:
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, OSError) as exc:
        raise TableError("error.import.unreadable_file") from exc
    try:
        sheet = workbook.active or workbook.worksheets[0]
        return [[cell_text(value) for value in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()


def _decode(content: bytes) -> str:
    if content.startswith((b"\xff\xfe", b"\xfe\xff")):  # Excel's "Unicode text" export
        return content.decode("utf-16")
    for encoding in ("utf-8-sig", "cp1254"):  # cp1254: CSVs saved by Turkish Excel
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    return content.decode("latin-1")


def _delimiter(text: str) -> str:
    first = next((line for line in text.splitlines() if line.strip()), "")
    counts = {candidate: first.count(candidate) for candidate in (",", ";", "\t", "|")}
    best = max(counts, key=counts.get)
    return best if counts[best] else ","


def _text_rows(text: str) -> list[list[str]]:
    reader = csv.reader(io.StringIO(text), delimiter=_delimiter(text))
    return [[cell_text(cell) for cell in row] for row in reader]


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows: list[list[str]] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            self._cell = []
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self.rows[-1].append(cell_text("".join(self._cell)))
            self._cell = None

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def _html_rows(text: str) -> list[list[str]]:
    parser = _TableParser()
    parser.feed(text)
    parser.close()
    return parser.rows


_SS = "{urn:schemas-microsoft-com:office:spreadsheet}"


def _spreadsheet_ml_rows(content: bytes) -> list[list[str]]:
    root = ElementTree.fromstring(content)
    sheet = root.find(f"{_SS}Worksheet")
    table = sheet.find(f"{_SS}Table") if sheet is not None else None
    rows: list[list[str]] = []
    for row in table.findall(f"{_SS}Row") if table is not None else []:
        cells: list[str] = []
        for cell in row.findall(f"{_SS}Cell"):
            index = cell.get(f"{_SS}Index")
            if index and index.isdigit():
                cells.extend([""] * max(0, int(index) - 1 - len(cells)))
            data = cell.find(f"{_SS}Data")
            text = "".join(data.itertext()) if data is not None else ""
            if data is not None and data.get(f"{_SS}Type") == "DateTime":
                text = re.sub(r"T00:00:00(\.0+)?$", "", text)
            number = data is not None and data.get(f"{_SS}Type") == "Number" and "." in text
            cells.append(NumberCell(text.strip()) if number else cell_text(text))
        rows.append(cells)
    return rows


def _with_header(raw: list[list[str]]) -> Table:
    filled = [(number, cells) for number, cells in enumerate(raw, start=1) if any(cells)]
    if not filled:
        return Table(header=[])
    candidates = filled[:_HEADER_SEARCH_ROWS]
    header_at = next((i for i, (_, cells) in enumerate(candidates) if sum(1 for c in cells if c) >= 2), 0)
    header = list(filled[header_at][1])
    while header and not header[-1]:
        header.pop()
    width = len(header)
    rows = [(number, (cells + [""] * width)[:width]) for number, cells in filled[header_at + 1 :]]
    return Table(header=header, rows=[(number, cells) for number, cells in rows if any(cells)])
