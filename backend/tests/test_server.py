"""The installation itself: the secret key, the health check, request ids and error reporting."""

import logging
import os
import secrets
import subprocess
import sys
import time

import pytest
from django.conf import settings as django_settings
from django.core import signing
from django.db import DatabaseError
from pydantic import ValidationError

from api import health
from apps.uploads.links import LINK_SALT
from config import Settings, settings

STRONG_KEY = secrets.token_urlsafe(50)
# What a secret looks like when it is printed: public, so anything signed with it could be forged by anyone.
MASK = "**********"


@pytest.mark.parametrize(
    "key",
    ["secret", "your_secret_key_here", MASK, "a" * 64, "django-insecure-" + STRONG_KEY],
    ids=["short", "placeholder", "printed secret", "one character", "insecure prefix"],
)
def test_production_does_not_start_with_a_weak_secret_key(key):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(_env_file=None, debug=False, secret_key=key)
    assert Settings(_env_file=None, debug=False, secret_key=STRONG_KEY)


@pytest.mark.parametrize("key", ["", "short"], ids=["default", "short"])
def test_a_development_key_is_warned_about_once(key):
    """In a server process of its own: once at the start, and not again at each token."""
    code = (
        "import api.main, jwt\n"
        "from api.auth.services import JWT_SECRET_KEY\n"
        "for _ in range(3): jwt.decode(jwt.encode({}, JWT_SECRET_KEY), JWT_SECRET_KEY, algorithms=['HS256'])\n"
    )
    env = {**os.environ, "DEBUG": "true"}
    env.pop("SECRET_KEY", None)
    if key:
        env["SECRET_KEY"] = key
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True)
    assert done.stderr.count("SECRET_KEY") == 1 and "InsecureKeyLengthWarning" not in done.stderr
    assert not key or key not in done.stderr.replace("too short", "")


@pytest.mark.django_db(transaction=True)
async def test_links_are_signed_with_the_real_secret_key(client, owner_user):
    assert django_settings.SECRET_KEY == settings.secret_key.get_secret_value() != MASK
    payload = {"k": "file", "o": "1", "v": str(owner_user.pk), "e": int(time.time()) + 600}
    forged = signing.Signer(key=MASK, salt=LINK_SALT).sign_object(payload)
    assert (await client.get(f"/api/v1/private-files/{forged}")).status_code == 404


@pytest.mark.django_db(transaction=True)
async def test_the_health_check_says_what_is_wrong_but_no_details(client, monkeypatch):
    healthy = await client.get("/api/v1/health")
    assert (healthy.status_code, healthy.json()["status"]) == (200, "ok")

    def broken():
        raise DatabaseError("could not connect to db.internal as app_user")

    monkeypatch.setattr(health, "database_status", broken)
    down = await client.get("/api/v1/health")
    assert (down.status_code, down.json()["checks"]["database"]) == (503, "error")
    assert "db.internal" not in down.text


@pytest.mark.django_db(transaction=True)
async def test_a_request_id_from_outside_is_kept_only_when_it_is_harmless(client):
    kept = await client.get("/api/v1/health", headers={"X-Request-ID": "proxy-12345678"})
    assert kept.headers["x-request-id"] == "proxy-12345678"
    replaced = await client.get("/api/v1/health", headers={"X-Request-ID": 'x" level="CRITICAL'})
    assert len(replaced.headers["x-request-id"]) == 32


def test_error_reports_carry_no_personal_data(monkeypatch):
    import sentry_sdk

    from config.sentry import SentrySettings
    from core.settings.sentry import init_sentry

    sent = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **options: sent.update(options))
    assert init_sentry(SentrySettings(dsn=""), "1") is False
    assert sent == {}
    init_sentry(SentrySettings(dsn="https://key@errors.example.org/1"), "1")
    assert sent["send_default_pii"] is False


def test_the_request_id_is_on_every_log_line():
    import json

    from core.log_formatting import JsonFormatter, RequestIdFilter, request_id_var

    record = logging.LogRecord("app", logging.INFO, "", 0, "saved", (), None)
    token = request_id_var.set("proxy-12345678")
    try:
        RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)
    assert json.loads(JsonFormatter().format(record))["request_id"] == "proxy-12345678"


def test_the_admin_site_is_closed_unless_it_is_switched_on(monkeypatch):
    monkeypatch.delenv("DJANGO_ADMIN", raising=False)
    assert Settings(_env_file=None, debug=True).django_admin is False


def test_production_warns_when_mails_go_to_the_log():
    with pytest.warns(UserWarning, match="EMAIL__BACKEND"):
        Settings(_env_file=None, debug=False, secret_key=STRONG_KEY)
