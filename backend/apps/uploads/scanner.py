"""Virus scanners behind the upload pipeline: clamd over its socket, or the EICAR-only fake (development under
DEBUG, and every test)."""

from typing import BinaryIO

from . import clamd
from .conf import settings

EICAR_MARKER = b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE"


class FakeScanner:
    """Development and tests only: the EICAR string is infected, everything else passes."""

    def scan(self, source: BinaryIO) -> clamd.Verdict:
        source.seek(0)
        if EICAR_MARKER in source.read():
            return clamd.Verdict(infected=True, signature="Eicar-Test-Signature")
        return clamd.Verdict(infected=False)


class ClamdScanner:
    def __init__(self, url: str, timeout: float):
        self.url, self.timeout = url, timeout

    def scan(self, source: BinaryIO) -> clamd.Verdict:
        source.seek(0)
        return clamd.instream(self.url, source, timeout=self.timeout)


def get_scanner():
    """The scanner of uploads, or None when none is configured."""
    from config import settings as app_settings

    if settings.scan_fake and app_settings.debug:
        return FakeScanner()
    if settings.clamd_url:
        return ClamdScanner(settings.clamd_url, settings.clamd_timeout_seconds)
    return None


def scan_required() -> bool:
    from config import settings as app_settings

    return settings.require_scan or not app_settings.debug
