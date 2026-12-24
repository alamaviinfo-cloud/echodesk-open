"""Process logging: readable lines in development, JSON lines in production (`LOG__FORMAT=json`).

Everything goes to the console (the container's log); every record carries the id of the
HTTP request it was logged in. In JSON mode uvicorn's own loggers use the same handler, so
access logs are JSON too.
"""

from config import settings
from config.log import LogFormat, LogSettings

__all__ = ["LOGGING"]

UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def build_logging(log: LogSettings) -> dict:
    def own_handler_only() -> dict:
        return {"handlers": ["console"], "level": log.level, "propagate": False}

    loggers = {
        # Django's default config would also print these through its own DEBUG-only handler.
        "django": own_handler_only(),
        "django.db.backends": {"level": log.db_level},
        # httpx logs every request URL at INFO.
        "httpx": {"level": "WARNING"},
        # At DEBUG the AI provider's SDK writes whole requests, the photographed pages included.
        "anthropic": {"level": "WARNING"},
        "httpx2": {"level": "WARNING"},
        "httpcore2": {"level": "WARNING"},
        "httpcore": {"level": "WARNING"},
    }
    if log.format == LogFormat.json:
        loggers |= {name: own_handler_only() for name in UVICORN_LOGGERS}
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "filters": {"request_id": {"()": "core.log_formatting.RequestIdFilter"}},
        "formatters": {
            "plain": {"format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"},
            "json": {"()": "core.log_formatting.JsonFormatter"},
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "json" if log.format == LogFormat.json else "plain",
                "filters": ["request_id"],
            },
        },
        "root": {"handlers": ["console"], "level": log.level},
        "loggers": loggers,
    }


LOGGING = build_logging(settings.log)
