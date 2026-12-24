"""Links that are a key by themselves never reach the logs."""

import logging

import pytest

from core.log_formatting import LinkTokenRedactFilter, install_access_redaction, redact_link_tokens

TOKEN = "s3cret-Token_value:1.2"


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/private-files/{}",
        "/api/v1/charities/invitations/{}",
        "/api/v1/charities/invitations/{}/accept",
        "/api/v1/public/surveys/{}",
        "/api/v1/public/surveys/{}/responses",
        "/api/v1/public/forms/{}",
        "/api/v1/public/auto-notifications/unsubscribe/{}",
    ],
)
def test_the_access_log_shows_the_path_without_the_token(path):
    record = logging.LogRecord(
        "uvicorn.access",
        logging.INFO,
        "",
        0,
        '%s - "%s %s HTTP/%s" %d',
        ("203.0.113.5:1", "GET", path.format(TOKEN) + "?download=1", "1.1", 200),
        None,
    )
    assert LinkTokenRedactFilter().filter(record)
    line = record.getMessage()
    assert TOKEN not in line
    assert path.format("…") + "?download=1" in line


def test_every_public_route_with_a_token_is_masked():
    """A new public link must be added to the mask."""
    from api.main import fastapi_app
    from tests.isolation_helpers import operations

    paths = [path for _, path in operations(fastapi_app) if "token}" in path or "token:" in path]
    assert len(paths) >= 8
    unmasked = [path for path in paths if TOKEN in redact_link_tokens("/api/v1" + path.replace("{token}", TOKEN))]
    assert not unmasked


def test_other_paths_stay_readable():
    path = "/api/v1/charities/5f0c/members?page=2"
    assert redact_link_tokens(path) == path


def test_the_filter_is_installed_once():
    logger = logging.getLogger("tests.access")
    install_access_redaction(logger.name)
    install_access_redaction(logger.name)
    assert len(logger.filters) == 1
    import api.main  # noqa: F401

    assert any(isinstance(f, LinkTokenRedactFilter) for f in logging.getLogger("uvicorn.access").filters)
