"""IBAN checks: normalize, validate, mask."""

import re

_IBAN = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}")
_IBAN_SEPARATORS = re.compile(r"[\s-]+")


def normalize_iban(value: str) -> str:
    return _IBAN_SEPARATORS.sub("", value or "").upper()


def is_valid_iban(iban: str) -> bool:
    """ISO 13616 mod-97 check; Turkish IBANs (TR…) must be 26 characters."""
    if not _IBAN.fullmatch(iban or ""):
        return False
    if iban.startswith("TR") and len(iban) != 26:
        return False
    rearranged = iban[4:] + iban[:4]
    digits = "".join(str(int(ch, 36)) for ch in rearranged)
    return int(digits) % 97 == 1


def mask_iban(iban: str) -> str:
    """`TR** **** 12 34`: country code and the last four characters only."""
    if not iban:
        return ""
    return f"{iban[:2]}** **** {iban[-4:-2]} {iban[-2:]}"
