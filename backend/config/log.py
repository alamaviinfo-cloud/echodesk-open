from enum import Enum

from pydantic_settings import BaseSettings


class LogFormat(str, Enum):
    # Human-readable lines (development).
    plain = "plain"
    # One JSON object per line, for log collectors (production).
    json = "json"


class LogSettings(BaseSettings):
    """Process logging (env prefix LOG__). See `core/settings/logging.py`."""

    format: LogFormat = LogFormat.plain
    level: str = "INFO"
    # SQL query logging is very chatty; raise it to DEBUG only while investigating.
    db_level: str = "WARNING"
