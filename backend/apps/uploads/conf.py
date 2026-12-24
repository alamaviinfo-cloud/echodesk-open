"""Settings of the upload pipeline (env prefix `UPLOADS__`).

Fail closed: in production every upload is refused with 503 `error.uploads.scan_unavailable` when no scanner
answers, so set `UPLOADS__CLAMD_URL`. Development without clamd passes unscanned files with a warning unless
`UPLOADS__REQUIRE_SCAN=true`; `UPLOADS__SCAN_FAKE` (a fake that knows only the EICAR test file) counts only under
DEBUG. Tests force the fake scanner.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class UploadsSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="UPLOADS__",
        env_file=Path(__file__).resolve().parent.parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    clamd_url: str = ""  # unix:///tmp/clamd.socket or tcp://clamav:3310
    clamd_timeout_seconds: float = 30.0
    scan_fake: bool = False
    # Outside DEBUG a missing scanner always refuses; under DEBUG only when this is set.
    require_scan: bool = False
    # Re-encode refuses images above this many pixels (read from the header, before decoding).
    max_image_pixels: int = 40_000_000


settings = UploadsSettings()
