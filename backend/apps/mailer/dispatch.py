"""Deliver queued e-mails after the transaction commits, off the request path.

A small thread pool talks to the mail server, so an
API call never waits on SMTP and a mail failure never reaches the code that queued
it. Whatever the threads miss (process restart, server down) is retried by the
`send_pending_emails` command.
"""

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from django.db import connections, transaction

from config import settings

logger = logging.getLogger(__name__)

_executor: ThreadPoolExecutor | None = None
_executor_lock = Lock()


def deliver_after_commit(email_id: int) -> None:
    transaction.on_commit(lambda: run_in_background(_deliver, email_id), robust=True)


def run_in_background(job, *args) -> None:
    """Hands a job to the mail threads (tests replace this to run jobs inline)."""
    _get_executor().submit(_guarded, job, *args)


def _deliver(email_id: int) -> None:
    from apps.mailer.services import deliver_one

    deliver_one(email_id)


def _guarded(job, *args) -> None:
    try:
        job(*args)
    except Exception:
        logger.exception("e-mail delivery job failed")
    finally:
        # Each mail thread holds its own DB connection; hand it back after every job.
        connections.close_all()


def _get_executor() -> ThreadPoolExecutor:
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(max_workers=max(1, settings.email.workers), thread_name_prefix="mailer")
        return _executor
