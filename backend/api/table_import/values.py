"""Turkish-aware cleaning of spreadsheet values.

Parsers return ``None`` for an empty cell and raise ``ValueError`` for a value
they can't read, so callers decide whether that is an error or a warning.
"""

import re
import unicodedata
from datetime import date, timedelta
from decimal import Decimal

_FOLD = str.maketrans({"ç": "c", "ğ": "g", "ı": "i", "ö": "o", "ş": "s", "ü": "u", "â": "a", "î": "i", "û": "u"})


def fold(text) -> str:
    """Case/accent/punctuation-insensitive words: "T.C. Kimlik No:" → "t c kimlik no"."""
    lowered = unicodedata.normalize("NFKD", str(text or "").lower().translate(_FOLD))
    plain = "".join(ch for ch in lowered if not unicodedata.combining(ch)).translate(_FOLD)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def fold_key(text) -> str:
    """`fold` without spaces, so "E-posta", "e posta" and "Eposta" are one key."""
    return fold(text).replace(" ", "")


# ── names ──


def _tr_upper(ch: str) -> str:
    return {"i": "İ", "ı": "I"}.get(ch, ch.upper())


def _tr_lower(text: str) -> str:
    return text.replace("İ", "i").replace("I", "ı").lower()


def tidy_name(text: str) -> str:
    """Collapse spaces; "AYŞE NUR" / "ayşe nur" → "Ayşe Nur" (mixed case is left as typed)."""
    cleaned = " ".join(str(text or "").split())
    if not cleaned or not (cleaned.isupper() or cleaned.islower()):
        return cleaned
    words = []
    for word in cleaned.split(" "):
        lower = _tr_lower(word)
        parts = re.split(r"([-'’])", lower)  # Ayşe-Nur, O'Brien
        words.append("".join(_tr_upper(p[0]) + p[1:] if p and p not in "-'’" else p for p in parts))
    return " ".join(words)


def split_full_name(text: str) -> tuple[str, str]:
    """ "Ayşe Nur Yılmaz" → ("Ayşe Nur", "Yılmaz"); "YILMAZ, Ayşe" → ("Ayşe", "Yılmaz")."""
    cleaned = " ".join(str(text or "").split())
    if "," in cleaned:
        last, _, first = cleaned.partition(",")
        return tidy_name(first), tidy_name(last)
    parts = cleaned.split(" ")
    if len(parts) == 1:
        return tidy_name(parts[0]), ""
    return tidy_name(" ".join(parts[:-1])), tidy_name(parts[-1])


# ── dates ──

_MONTHS = {
    "ocak": 1,
    "oca": 1,
    "subat": 2,
    "sub": 2,
    "mart": 3,
    "mar": 3,
    "nisan": 4,
    "nis": 4,
    "mayis": 5,
    "may": 5,
    "haziran": 6,
    "haz": 6,
    "temmuz": 7,
    "tem": 7,
    "agustos": 8,
    "agu": 8,
    "ags": 8,
    "eylul": 9,
    "eyl": 9,
    "ekim": 10,
    "eki": 10,
    "kasim": 11,
    "kas": 11,
    "aralik": 12,
    "ara": 12,
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "april": 4,
    "apr": 4,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}
_ISO = re.compile(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?:[ T].*)?$")
_NUMERIC = re.compile(r"^(\d{1,2})[./\- ](\d{1,2})[./\- ](\d{4}|\d{2})$")
_NAMED = re.compile(r"^(\d{1,2})[ ./-]*([a-z]+)[ ./-]*(\d{4})$")
_EXCEL_SERIAL = re.compile(r"^\d{5}(?:\.0+)?$")
_EXCEL_EPOCH = date(1899, 12, 30)


def _full_year(year: str, today: date) -> int:
    if len(year) == 4:
        return int(year)
    # Two-digit years are past dates here (birth dates): "85" → 1985, "05" → 2005.
    short = int(year)
    return 2000 + short if short <= today.year % 100 else 1900 + short


def parse_date(text, *, today: date | None = None) -> date | None:
    """Day-first like Türkiye: 12.04.1990, 12/04/1990, 12-4-90, 1990-04-12, 12 Nisan 1990, Excel serials."""
    value = " ".join(str(text or "").split())
    if not value:
        return None
    today = today or date.today()
    if match := _ISO.match(value):
        year, month, day = (int(part) for part in match.groups())
        return date(year, month, day)
    if match := _NUMERIC.match(value):
        first, second, year = match.groups()
        full_year = _full_year(year, today)
        try:
            return date(full_year, int(second), int(first))
        except ValueError:
            return date(full_year, int(first), int(second))  # US order, when day-first can't be right
    if match := _NAMED.match(fold(value)):
        day, month_name, year = match.groups()
        if month_name in _MONTHS:
            return date(int(year), _MONTHS[month_name], int(day))
    if _EXCEL_SERIAL.match(value):
        return _EXCEL_EPOCH + timedelta(days=int(float(value)))
    raise ValueError(value)


# ── phone numbers ──


def phone_digits(text) -> str:
    """Comparable digits: a Turkish number becomes its 10 national digits whatever its format."""
    digits = re.sub(r"\D", "", str(text or ""))
    if digits.startswith("00"):
        digits = digits[2:]
    if len(digits) == 12 and digits.startswith("90"):
        return digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        return digits[1:]
    return digits


def normalize_phone(text) -> str | None:
    """ "0555 000 00 01", "5550000001", "+90 (555) 000-0001" → "+90 555 000 00 01".

    Foreign numbers written with + or 00 keep their digits ("+49 30 0000001" → "+49300000001").
    """
    raw = " ".join(str(text or "").split())
    if not raw:
        return None
    national = phone_digits(raw)
    if len(national) == 10 and national[0] in "2345":
        return f"+90 {national[:3]} {national[3:6]} {national[6:8]} {national[8:]}"
    international = raw.startswith("+") or raw.startswith("00")
    if international and 8 <= len(national) <= 15:
        return f"+{national}"
    raise ValueError(raw)


# ── small values ──

_TRUE = {"evet", "e", "yes", "y", "true", "1", "x", "var", "onayli", "onaylandi", "onay", "tamam", "ok", "verildi"}
_FALSE = {"hayir", "h", "no", "n", "false", "0", "yok", "onaysiz", "verilmedi"}


def parse_bool(text) -> bool | None:
    key = fold(text)
    if not key and str(text or "").strip() in ("✓", "✔"):
        return True
    if not key:
        return None
    if key in _TRUE:
        return True
    if key in _FALSE:
        return False
    raise ValueError(text)


# 6.500 / 6,500 / 1.234.567, then maybe the other separator and the cents; or digits without grouping.
_GROUPED = re.compile(r"(-?(?![0٠۰])\d{1,3}([.,])\d{3}(?:\2\d{3})*)(?:(?!\2)[.,](\d*))?")
_PLAIN = re.compile(r"(-?\d+)(?:[.,](\d*))?")


def parse_amount(text) -> Decimal | None:
    """An amount of money as people write it, in either style: "6.500", "6,500" and "6 500" → 6500, "6.500,50" and
    "6,500.50" → 6500.50, "6.5" → 6.5. A single separator before exactly three digits marks thousands: money has no
    three decimals here, so this is not for measurements. Digits grouped in no known way ("65.00.0", "6500.500") are
    refused."""
    written = "".join(str(text or "").split())
    if not written:
        return None
    if found := _GROUPED.fullmatch(written):
        whole, cents = re.sub("[.,]", "", found[1]), found[3]
    elif found := _PLAIN.fullmatch(written):
        whole, cents = found[1], found[2]
        if len(cents or "") == 3 and int(whole):
            raise ValueError(text)
    else:
        raise ValueError(text)
    return Decimal(f"{whole}.{cents or 0}")


def split_list(text) -> list[str]:
    """ "First aid, Photography; Driver⏎Cook" → four items, duplicates (any case) dropped."""
    items: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[,;\n|•·]+", str(text or "")):
        item = " ".join(part.split()).strip(" -–")
        if item and fold_key(item) not in seen:
            seen.add(fold_key(item))
            items.append(item)
    return items


def parse_range(text) -> tuple[int, int] | None:
    """Hours like "4-8", "4 – 8 hours", "5" → (min, max)."""
    numbers = [int(n) for n in re.findall(r"\d+", str(text or ""))]
    if not numbers:
        if str(text or "").strip():
            raise ValueError(text)
        return None
    low, high = numbers[0], numbers[1] if len(numbers) > 1 else numbers[0]
    if low > high:
        low, high = high, low
    return low, high


def is_valid_tc_kimlik(number: str) -> bool:
    """The official check digits of a Turkish national ID (11 digits, not starting with 0)."""
    if len(number) != 11 or not number.isdigit() or number[0] == "0":
        return False
    digits = [int(d) for d in number]
    if (sum(digits[0:9:2]) * 7 - sum(digits[1:8:2])) % 10 != digits[9]:
        return False
    return sum(digits[:10]) % 10 == digits[10]


def choice_lookup(synonyms: dict[str, str]) -> dict[str, str]:
    """Synonym → value with folded keys, built once for `match_choice`."""
    return {fold_key(word): value for word, value in synonyms.items()}


def match_choice(text, lookup: dict[str, str]) -> str | None:
    """The value whose synonym the cell is; None for an empty cell, ValueError if unknown."""
    key = fold_key(text)
    if not key:
        return None
    if key in lookup:
        return lookup[key]
    raise ValueError(text)
