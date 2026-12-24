"""Settings of the photo import (env prefix `PHOTO_IMPORT__`). The model, its price and the spending caps are in
`config/ai.py`.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class PhotoImportSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PHOTO_IMPORT__",
        env_file=Path(__file__).resolve().parent.parent.parent / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    pages_per_upload: int = 20
    # The organization's pages per local day, every person and mode together (a runaway loop of uploads stops here).
    pages_per_day: int = 200
    max_file_mb: int = 20
    # One upload altogether (its files are held in memory while they are checked).
    max_upload_mb: int = 80
    # Drafts nobody approved are deleted after this many days.
    retention_days: int = 30
    # One read answers in one call (16 000 output tokens, thinking included): about 40 children fit, so a list draft
    # is one page and holds at most this many rows; beyond it the rest is not read and the draft says so.
    max_rows: int = 40
    list_pages_per_draft: int = 1
    # What one draft sends at most (its pages as JPEG, before base64): the request stays under the API's size limit.
    max_send_mb: int = 20
    max_members: int = 30
    # A read still "reading" after this long was interrupted (a killed worker): it fails and may be retried.
    stale_read_minutes: int = 20
    # How often one draft may be sent to the model; then a new photo makes a new draft.
    max_sends_per_draft: int = 3
    # The scheduler runs its jobs one after another: one minute's reading takes at most this many drafts and stops
    # claiming new ones after `tick_budget_seconds` (a read may take minutes), so mail and other jobs keep moving.
    drafts_per_tick: int = 2
    tick_budget_seconds: int = 180


settings = PhotoImportSettings()
