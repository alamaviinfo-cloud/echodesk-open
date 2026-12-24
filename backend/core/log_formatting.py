"""Log record helpers used by `core/settings/logging.py`: request ids, JSON lines, link-token redaction.

`request_id_var` is set per HTTP request by `api.request_id.RequestIdMiddleware`; the
filter copies it onto every record logged while that request runs (asgiref carries
context variables into `sync_to_async` threads too).

Byte links (`/private-files/{token}`, …) carry their capability in the path, so uvicorn's
access log would write a still-valid link to the container log. `LinkTokenRedactFilter` (on `uvicorn.access`,
installed by `install_access_redaction` from `api.main`) replaces the token with `…`.
"""

import json
import logging
import re
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get() or "-"
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line: ts, level, logger, message, request_id, exc_info."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = getattr(record, "request_id", "")
        if request_id and request_id != "-":
            entry["request_id"] = request_id
        if record.exc_info:
            entry["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            entry["stack_info"] = self.formatStack(record.stack_info)
        return json.dumps(entry, ensure_ascii=False, default=str)


# Whoever holds one of these links may open the file, take the membership, answer the form or stop the mails, so the
# tokens stay out of the logs.
_LINK_TOKEN_PATH = re.compile(
    r"(/(?:private-files|charities/invitations|public/(?:surveys|forms|auto-notifications/unsubscribe))/)[^/?#\s\"]+"
)


def redact_link_tokens(text: str) -> str:
    return _LINK_TOKEN_PATH.sub(r"\1…", text)


class LinkTokenRedactFilter(logging.Filter):
    """Rewrites link tokens out of a record's message and string arguments (uvicorn's access line passes the path
    as an argument)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_link_tokens(record.msg)
        if isinstance(record.args, tuple):
            record.args = tuple(redact_link_tokens(a) if isinstance(a, str) else a for a in record.args)
        return True


def install_access_redaction(logger_name: str = "uvicorn.access") -> None:
    """Attach the filter to the access logger itself (whatever handler uvicorn or `LOGGING` gave it); idempotent."""
    logger = logging.getLogger(logger_name)
    if not any(isinstance(f, LinkTokenRedactFilter) for f in logger.filters):
        logger.addFilter(LinkTokenRedactFilter())
