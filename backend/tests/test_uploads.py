"""The upload pipeline: the bytes decide the type, everything is scanned, photos lose their location, and nothing passes
while no scanner answers."""

import io

import pytest
from asgiref.sync import sync_to_async
from openpyxl import Workbook
from PIL import Image

from api.main import fastapi_app
from apps.uploads import clamd, pipeline, scanner
from tests.conftest import auth_headers
from tests.isolation_helpers import ModelFactory, file_fields, find_route, json_id, operations
from tests.people import switch_modules, unlock_orphans
from tests.test_tenant_isolation import EXTRA, ROW_DEFAULTS, _payload, _url, model_of, path_label
from tests.upload_fixtures import DOCX, JPEG, PNG

pytestmark = pytest.mark.django_db(transaction=True)

EICAR = rb"X5O!P%@AP[4\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
ANYTHING = pipeline.Policy(pipeline.DOCUMENTS, 1000)
UPLOADS = [
    (method, path) for method, path in operations(fastapi_app) if file_fields(find_route(fastapi_app, method, path))
]
# What a route asks for besides the file.
FORM_FIELDS = {("POST", "/charities/{charity_id}/orphans/photo-import/uploads"): {"mode": "form"}}


def _infected() -> list[tuple[str, bytes]]:
    """Files of every kind a route may want, each a real one with the test virus in it."""
    sheet = io.BytesIO()
    Workbook().save(sheet)
    return [
        ("photo.jpg", JPEG + EICAR),
        ("letter.docx", DOCX + EICAR),
        ("list.xlsx", sheet.getvalue() + EICAR),
        ("list.csv", b"name\n" + EICAR),
    ]


def _refusal(call) -> tuple[str, int]:
    with pytest.raises(pipeline.UploadRefused) as refused:
        call()
    return refused.value.code, refused.value.status


# ── Every route that takes a file ────────────────────────────────────────────


def test_the_upload_routes_are_found():
    assert len(UPLOADS) >= 15


@pytest.fixture
def everything_open(charity, owner_user):
    from apps.modules.catalog import MODULE_KEYS

    switch_modules(charity, **dict.fromkeys(MODULE_KEYS, True))
    unlock_orphans(owner_user, charity)


@pytest.mark.parametrize("operation", UPLOADS, ids=" ".join)
async def test_no_upload_route_takes_an_infected_file(
    client, charity, owner_user, make_user, everything_open, monkeypatch, operation
):
    from pydantic import SecretStr

    from apps.photo_import.models import PhotoImportSettings
    from config import settings as app_settings

    method, path = operation
    monkeypatch.setattr(app_settings.ai, "api_key", SecretStr("not-a-real-key"))
    own = ModelFactory(charity, make_user, ROW_DEFAULTS)

    def prepare():
        PhotoImportSettings.objects.create(charity=charity, enabled=True)
        route = find_route(fastapi_app, method, path)
        url = _url(path, charity.id, lambda name: json_id(own.get(model_of(path_label(path, name))).pk))
        payload = _payload(route, lambda name: json_id(own.get(model_of(path_label(path, name))).pk))
        extra = {**EXTRA.get((method, path), {}), **FORM_FIELDS.get((method, path), {})}
        for name, value in extra.items():
            payload.setdefault("data", {})[name] = value(own) if callable(value) else value
        return route, url, payload

    route, url, payload = await sync_to_async(prepare)()
    codes = set()
    for file in _infected():
        payload["files"] = {name: file for name in file_fields(route)}
        answer = await client.request(method, url, headers=auth_headers(owner_user), **payload)
        assert answer.status_code >= 400, answer.text[:200]
        codes.add(str(answer.json()["detail"]))
    assert pipeline.INFECTED in codes, codes


# ── The pipeline itself ──────────────────────────────────────────────────────


def test_the_bytes_decide_the_type_never_the_name():
    assert pipeline.check(PNG, "holiday.pdf", ANYTHING)["content_type"] == "image/png"
    for content, name in (
        (b"<html><script>alert(1)</script></html>", "photo.png"),
        (b"MZ\x90\x00" + b"\x00" * 60, "report.pdf"),
        (b'<svg xmlns="http://www.w3.org/2000/svg"/>', "logo.png"),
    ):
        assert _refusal(lambda content=content, name=name: pipeline.check(content, name, ANYTHING)) == (
            pipeline.FILE_TYPE_NOT_ALLOWED,
            415,
        )


def test_empty_and_too_large_files_are_refused():
    assert _refusal(lambda: pipeline.check(b"", "a.txt", ANYTHING))[1] == 415
    assert _refusal(lambda: pipeline.check(b"a" * 1001, "a.txt", ANYTHING)) == (pipeline.FILE_TOO_LARGE, 413)


def test_a_photo_loses_its_location():
    photo = io.BytesIO()
    exif = Image.Exif()
    exif.get_ifd(0x8825).update({1: "N", 2: (41.0, 0.0, 0.0)})
    exif[0x010F] = "CameraMaker"
    Image.new("RGB", (16, 12)).save(photo, "JPEG", exif=exif)
    assert Image.open(io.BytesIO(photo.getvalue())).getexif().get_ifd(0x8825)

    kept = pipeline.check(photo.getvalue(), "photo.jpg", ANYTHING.but(max_bytes=100_000))["content"]
    assert b"CameraMaker" not in kept
    assert not Image.open(io.BytesIO(kept)).getexif().get_ifd(0x8825)


def test_broken_pictures_and_decompression_bombs_are_refused(monkeypatch):
    assert _refusal(lambda: pipeline.check(JPEG[:200], "photo.jpg", ANYTHING)) == (pipeline.IMAGE_UNREADABLE, 415)
    monkeypatch.setattr(pipeline.settings, "max_image_pixels", 100)
    assert _refusal(lambda: pipeline.check(PNG, "photo.png", ANYTHING)) == (pipeline.IMAGE_UNREADABLE, 415)


def test_names_never_carry_a_path():
    assert pipeline.safe_name("../../etc/passwd") == "passwd"
    assert pipeline.safe_name("C:\\Users\\me\\plan.docx") == "plan.docx"
    assert pipeline.safe_name("") == "file"


# ── Scanning fails closed ────────────────────────────────────────────────────


def test_without_a_scanner_production_takes_nothing(monkeypatch):
    from config import settings as app_settings

    monkeypatch.setattr(pipeline, "get_scanner", lambda: None)
    monkeypatch.setattr(app_settings, "debug", False)
    assert _refusal(lambda: pipeline.check(PNG, "a.png", ANYTHING)) == (pipeline.SCAN_UNAVAILABLE, 503)
    monkeypatch.setattr(app_settings, "debug", True)
    assert pipeline.check(PNG, "a.png", ANYTHING)["size"]
    monkeypatch.setattr(scanner.settings, "require_scan", True)
    assert _refusal(lambda: pipeline.check(PNG, "a.png", ANYTHING)) == (pipeline.SCAN_UNAVAILABLE, 503)


def test_a_scanner_that_does_not_answer_refuses(monkeypatch):
    class Down:
        def scan(self, source):
            raise clamd.Unavailable("connect")

    monkeypatch.setattr(pipeline, "get_scanner", Down)
    assert _refusal(lambda: pipeline.check(PNG, "a.png", ANYTHING)) == (pipeline.SCAN_UNAVAILABLE, 503)


def test_the_fake_scanner_never_runs_in_production(monkeypatch):
    from config import settings as app_settings

    monkeypatch.setattr(scanner.settings, "scan_fake", True)
    monkeypatch.setattr(scanner.settings, "clamd_url", "")
    monkeypatch.setattr(app_settings, "debug", False)
    assert scanner.get_scanner() is None
    monkeypatch.setattr(scanner.settings, "clamd_url", "tcp://clamav:3310")
    assert isinstance(scanner.get_scanner(), scanner.ClamdScanner)


@pytest.mark.parametrize("reply", ["", "stream: size limit exceeded ERROR", "garbage"])
def test_an_unclear_answer_of_the_scanner_is_no_pass(reply):
    with pytest.raises(clamd.Unavailable):
        clamd.parse(reply)
    assert clamd.parse("stream: OK").infected is False
    assert clamd.parse("stream: Eicar-Test-Signature FOUND").infected is True
