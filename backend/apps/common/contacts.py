"""E-mail addresses and phone numbers in one written form, so the same person is recognised wherever they are typed."""

import re

from django.core.exceptions import ValidationError
from django.core.validators import validate_email

_NON_DIGITS = re.compile(r"\D+")
_MIN_DIGITS, _MAX_DIGITS = 11, 15

# Arabic-Indic (U+0660-0669) and Eastern Arabic (U+06F0-06F9) digits read as 0-9.
ASCII_DIGITS = {**{0x0660 + i: ord("0") + i for i in range(10)}, **{0x06F0 + i: ord("0") + i for i in range(10)}}


def normalize_phone(raw: str) -> str:
    """Digits with the country code ("905550000001"), or "" when it is not a usable number.

    Turkish forms ("0555 000 00 01", "555…", "+90 555…", "0090…") become 90 + 10 digits; other numbers written with +
    or 00 keep their own country code.
    """
    text = (raw or "").translate(ASCII_DIGITS).strip()
    digits = _NON_DIGITS.sub("", text)
    if not digits:
        return ""
    if digits.startswith("00"):
        digits = digits[2:]
    elif text.startswith("+"):
        pass
    elif digits.startswith("0") and len(digits) == 11:
        digits = "90" + digits[1:]
    elif len(digits) == 10 and digits.startswith("5"):
        digits = "90" + digits
    if not (_MIN_DIGITS <= len(digits) <= _MAX_DIGITS):
        return ""
    if digits.startswith("90") and len(digits) != 12:
        return ""
    return digits


def normalize_email(raw: str) -> str:
    """The address trimmed and in lower case, or "" when it is not a valid one."""
    address = (raw or "").strip().lower()
    if not address:
        return ""
    try:
        validate_email(address)
    except ValidationError:
        return ""
    return address
