"""Files and folders: who sees which file, and the per-viewer links to the bytes."""

import time
from datetime import timedelta

import pytest
import time_machine
from asgiref.sync import sync_to_async
from django.utils import timezone

from apps.applications.models import ApplicationSubmission
from apps.beneficiaries.models import Beneficiary
from apps.files.models import CharityFile
from apps.rbac.models import Permission
from apps.tenants.models import Membership
from apps.uploads import links
from apps.volunteers.models import Volunteer
from tests.conftest import auth_headers
from tests.people import member_with, role_of, switch_modules
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)

READER = ("files.view",)


@pytest.fixture
def base(charity):
    return f"/api/v1/charities/{charity.id}"


@pytest.fixture
def as_owner(owner_user):
    return auth_headers(owner_user)


async def _upload(client, base, headers, content=PNG, name="plan.png", **form):
    answer = await client.post(f"{base}/files", files={"file": (name, content)}, data=form, headers=headers)
    assert answer.status_code == 201, answer.text
    return answer.json()


async def _names(client, base, user, **params) -> set:
    answer = await client.get(f"{base}/files", params=params, headers=auth_headers(user))
    assert answer.status_code == 200, answer.text
    return {row["name"] for row in answer.json()["results"]}


def _path(url: str) -> str:
    return "/api/v1" + url.split("/api/v1", 1)[1]


# ── Happy path ───────────────────────────────────────────────────────────────


async def test_a_file_from_upload_to_deletion(client, base, as_owner, owner_user):
    folder = (await client.post(f"{base}/folders", json={"name": "Plans"}, headers=as_owner)).json()
    made = await _upload(client, base, as_owner, name="plan.png", folder_id=folder["id"], tags='["2030"]')
    assert (made["mime_type"], made["folder_name"], made["tags"]) == ("image/png", "Plans", ["2030"])

    renamed = await client.patch(f"{base}/files/{made['id']}", json={"name": "New plan"}, headers=as_owner)
    assert renamed.json()["name"] == "New plan"
    assert await _names(client, base, owner_user) == {"New plan"}
    opened = await client.get(_path(made["download_url"]))
    assert opened.headers["content-type"] == "image/png"

    assert (await client.delete(f"{base}/files/{made['id']}", headers=as_owner)).status_code == 204
    assert await _names(client, base, owner_user) == set()
    # Deleted: a link from before does not open it any more.
    assert (await client.get(_path(made["download_url"]))).status_code == 404


async def test_deleting_a_folder_keeps_its_files(client, base, as_owner, owner_user):
    folder = (await client.post(f"{base}/folders", json={"name": "Plans"}, headers=as_owner)).json()
    await _upload(client, base, as_owner, name="plan.png", folder_id=folder["id"])
    assert (await client.delete(f"{base}/folders/{folder['id']}", headers=as_owner)).status_code == 204
    assert await _names(client, base, owner_user) == {"plan.png"}


# ── Who sees what ────────────────────────────────────────────────────────────


async def test_sensitive_files_and_files_of_other_modules_stay_hidden(client, charity, base, as_owner, make_user):
    from apps.beneficiaries.models import Beneficiary

    person = await Beneficiary.objects.acreate(charity=charity, first_name="Deniz", last_name="Example")
    plain = await _upload(client, base, as_owner, name="plain.png")
    secret = await _upload(client, base, as_owner, name="secret.png", is_sensitive="true")
    personal = await _upload(client, base, as_owner, name="personal.png", beneficiary_id=str(person.pk))

    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", *READER, "files.edit")
    assert await _names(client, base, reader) == {"plain.png"}
    assert (await client.get(f"{base}/files/{plain['id']}/download", headers=auth_headers(reader))).status_code == 307
    for hidden in (secret, personal):
        url = f"{base}/files/{hidden['id']}"
        assert (await client.get(f"{url}/download", headers=auth_headers(reader))).status_code == 404
        assert (await client.patch(url, json={"name": "x"}, headers=auth_headers(reader))).status_code == 404
    bulk = {"ids": [secret["id"], personal["id"]], "action": "tag", "tags": ["seen"]}
    answer = await client.post(f"{base}/files/bulk", json=bulk, headers=auth_headers(reader))
    assert answer.json()["succeeded"] == []

    case_worker = await sync_to_async(member_with)(
        charity, make_user, "worker@example.org", *READER, "beneficiaries.view"
    )
    assert await _names(client, base, case_worker) == {"plain.png", "personal.png"}


async def test_a_module_that_is_off_closes_its_files(client, charity, base, as_owner, owner_user):
    """Files is always there, so it must not be the way around the switch of the module a file belongs to."""
    everything = {"beneficiaries": True, "volunteers": True, "applications": True}
    await sync_to_async(switch_modules)(charity, **everything)
    person = await Beneficiary.objects.acreate(charity=charity, code="B-1", first_name="A")
    volunteer = await Volunteer.objects.acreate(charity=charity, first_name="V", email="v@example.org")
    made = {name: await _upload(client, base, as_owner, name=f"{name}.png") for name in ("plan", "aid", "help", "form")}
    await CharityFile.objects.filter(id=made["aid"]["id"]).aupdate(beneficiary=person)
    await CharityFile.objects.filter(id=made["help"]["id"]).aupdate(volunteer=volunteer)
    await ApplicationSubmission.objects.acreate(
        charity=charity,
        consent_at=timezone.now(),
        kind="volunteer",
        reference_code="R-1",
        files=[{"file_id": made["form"]["id"]}],
    )

    async def opened() -> tuple[set, set]:
        links_ = {n for n, f in made.items() if (await client.get(_path(f["download_url"]))).status_code == 200}
        return {n.removesuffix(".png") for n in await _names(client, base, owner_user)}, links_

    assert await opened() == (set(made), set(made))
    for module, closed in (("beneficiaries", {"aid"}), ("volunteers", {"help", "form"}), ("applications", {"form"})):
        await sync_to_async(switch_modules)(charity, **{**everything, module: False})
        left = set(made) - closed
        assert await opened() == (left, left), module


async def test_each_action_needs_its_own_permission(client, charity, base, as_owner, make_user):
    made = await _upload(client, base, as_owner)
    reader = auth_headers(await sync_to_async(member_with)(charity, make_user, "reader@example.org", *READER))
    url = f"{base}/files/{made['id']}"
    refused = [
        await client.post(f"{base}/files", files={"file": ("a.png", PNG)}, headers=reader),
        await client.patch(url, json={"name": "x"}, headers=reader),
        await client.delete(url, headers=reader),
        await client.post(f"{base}/files/bulk", json={"ids": [made["id"]], "action": "delete"}, headers=reader),
        await client.post(f"{base}/folders", json={"name": "Mine"}, headers=reader),
    ]
    assert [answer.status_code for answer in refused] == [403] * 5


# ── Links to the bytes ───────────────────────────────────────────────────────


async def test_a_link_follows_its_viewers_access(client, charity, base, as_owner, make_user):
    """Checked at every request: losing the permission or the membership ends it at once."""
    await _upload(client, base, as_owner, name="secret.png", is_sensitive="true")
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", *READER, "files.view_sensitive")
    listed = await client.get(f"{base}/files", headers=auth_headers(reader))
    link = _path(listed.json()["results"][0]["download_url"])
    opened = await client.get(link)
    assert opened.status_code == 200
    assert opened.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in opened.headers["content-security-policy"]

    role = await sync_to_async(role_of)(reader, charity)
    sensitive = await Permission.objects.aget(codename="files.view_sensitive")
    await role.permissions.aremove(sensitive)
    assert (await client.get(link)).status_code == 404
    await role.permissions.aadd(sensitive)
    assert (await client.get(link)).status_code == 200
    await Membership.objects.filter(user=reader).aupdate(status=Membership.Status.SUSPENDED)
    assert (await client.get(link)).status_code == 404


async def test_links_differ_by_viewer_and_lapse(client, charity, base, as_owner, owner_user, make_user):
    made = await _upload(client, base, as_owner)
    reader = await sync_to_async(member_with)(charity, make_user, "reader@example.org", *READER)
    listed = await client.get(f"{base}/files", headers=auth_headers(reader))
    assert listed.json()["results"][0]["download_url"] != made["download_url"]
    link = _path(made["download_url"])
    with time_machine.travel(timezone.now() + timedelta(minutes=31), tick=False):
        assert (await client.get(link)).status_code == 404


async def test_a_link_cannot_be_altered_or_used_for_another_kind(client, base, as_owner, owner_user):
    made = await _upload(client, base, as_owner)
    token = made["download_url"].rsplit("/", 1)[1]
    for forged in (token[:-1] + ("A" if token[-1] != "A" else "B"), "x", made["id"]):
        assert (await client.get(f"/api/v1/private-files/{forged}")).status_code == 404
    other_kind = await sync_to_async(links.mint)("task", made["id"], viewer=owner_user.pk)
    assert (await client.get(_path(other_kind))).status_code == 404
    assert links.mint("unknown", made["id"], viewer=owner_user.pk) == ""
    # Outside a request nobody is looking, so there is no link.
    assert links.mint("file", made["id"]) == ""


async def test_a_file_that_a_browser_could_run_is_only_downloaded(client, base, as_owner):
    page = b'<?xml version="1.0"?><x:script xmlns:x="http://www.w3.org/1999/xhtml">alert(1)</x:script>'
    made = await _upload(client, base, as_owner, content=page, name="page.xml")
    opened = await client.get(_path(made["download_url"]))
    assert opened.headers["content-type"].startswith("application/octet-stream")
    assert opened.headers["content-disposition"].startswith("attachment")


async def test_part_of_a_file(client, base, as_owner):
    link = _path((await _upload(client, base, as_owner))["download_url"])
    whole = (await client.get(link)).content
    part = await client.get(link, headers={"Range": "bytes=2-5"})
    assert (part.status_code, part.content) == (206, whole[2:6])
    assert part.headers["content-range"] == f"bytes 2-5/{len(whole)}"
    beyond = await client.get(link, headers={"Range": f"bytes={len(whole)}-"})
    assert beyond.status_code == 416


# ── Storage ──────────────────────────────────────────────────────────────────


async def test_files_live_on_private_storage_each_in_a_random_folder(client, base, as_owner, tmp_path):
    made = [await _upload(client, base, as_owner, name="plan.png") for _ in range(2)]
    stored = [(await CharityFile.objects.aget(pk=row["id"])).file.name for row in made]
    folders = [name.rsplit("/", 1)[0] for name in stored]
    assert folders[0] != folders[1]
    for name, row in zip(stored, made, strict=True):
        assert (tmp_path / "private_media" / name).exists()
        # Knowing the file's id does not tell where it is.
        assert row["id"].replace("-", "") not in name.replace("-", "")


def test_only_pictures_meant_to_be_shown_are_public():
    """Every other stored file belongs to somebody and opens only through a link."""
    from django.apps import apps
    from django.core.files.storage import storages
    from django.db.models import FileField

    public = {
        f"{model._meta.label}.{field.name}"
        for model in apps.get_models()
        for field in model._meta.get_fields()
        if isinstance(field, FileField) and field.storage != storages["private"]
    }
    assert public == {"tenants.Charity.logo", "volunteers.Volunteer.photo"}


def test_a_link_window_is_never_longer_than_half_an_hour():
    now = time.time()
    assert 15 * 60 <= links.expires_at(now) - now <= 30 * 60
