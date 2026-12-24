"""Shared fixtures. Every name, address and record in the tests is invented."""

import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from api.auth.services import create_access_token
from apps.accounts.models import User
from apps.rbac.models import Role, RoleAssignment
from apps.tenants.models import Charity, Membership


@pytest.fixture(autouse=True, scope="session")
def _fast_password_hashing():
    """Hash test passwords cheaply: the production hasher costs about 0.3 s of CPU per user."""
    from django.test import override_settings

    with override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]):
        yield


@pytest.fixture(autouse=True)
def _no_real_ai_key(monkeypatch):
    """Tests never use a developer's own key; a test about photo reading sets a fake one."""
    from pydantic import SecretStr

    from config import settings as app_settings

    monkeypatch.setattr(app_settings.ai, "api_key", SecretStr(""))


@pytest.fixture(autouse=True)
def _mail_delivered_inline(monkeypatch):
    """E-mails go to Django's test outbox (`mailoutbox`) on the test thread, never to the mail threads."""
    from apps.mailer import dispatch

    monkeypatch.setattr(dispatch, "run_in_background", lambda job, *args: job(*args))


@pytest.fixture(autouse=True)
def _empty_cache():
    """Rate limits and the module gate live in the cache; every test starts with an empty one."""
    from django.core.cache import cache

    cache.clear()


@pytest.fixture(autouse=True)
def _private_media_in_tmp(settings, tmp_path):
    """Uploads land in a temporary folder of the test, never in the checkout."""
    settings.STORAGES = {
        **settings.STORAGES,
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path / "private_media"},
        },
    }


@pytest.fixture(autouse=True)
def _uploads_fake_scanner(monkeypatch):
    """Tests never call a real virus scanner; the fake one only knows the EICAR test file."""
    from apps.uploads import pipeline, scanner

    monkeypatch.setattr(pipeline, "get_scanner", lambda: scanner.FakeScanner())


@pytest.fixture(autouse=True)
def _tasks_run_inline(settings):
    """Queued work runs inline, whatever the environment says."""
    settings.TASKS = {"default": {"BACKEND": "django.tasks.backends.immediate.ImmediateBackend", "QUEUES": ["default"]}}


@pytest.fixture
def api_url():
    return "/api/v1"


@pytest.fixture
async def client():
    """Async HTTP client wired to the FastAPI+Django ASGI app."""
    from api.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def make_user(db):
    """Factory to create users with unique emails."""
    counter = 0

    def _make(email=None, password="testpass123", **kwargs):
        nonlocal counter
        counter += 1
        if email is None:
            email = f"user{counter}@example.org"
        return User.objects.create_user(email=email, password=password, **kwargs)

    return _make


@pytest.fixture
def owner_user(make_user):
    return make_user(email="owner@example.org", first_name="Owner")


@pytest.fixture
def member_user(make_user):
    return make_user(email="member@example.org", first_name="Member")


@pytest.fixture
def outsider_user(make_user):
    """User who does NOT belong to any charity."""
    return make_user(email="outsider@example.org", first_name="Outsider")


@pytest.fixture
def seed_permissions(db):
    """Seed all permissions into the test database."""
    from django.core.management import call_command

    call_command("seed_permissions", verbosity=0)


@pytest.fixture
def charity(db, owner_user, seed_permissions):
    """Create a charity with default roles and an owner membership."""
    from apps.rbac.services import RBACService
    from apps.tenants.provisioning import add_owner

    charity = Charity.objects.create(
        name="Test Charity",
        slug="test-charity",
        created_by=owner_user,
    )
    RBACService.create_default_roles(charity)
    add_owner(charity, owner_user)
    return charity


@pytest.fixture
def member_membership(charity, member_user):
    """Create a membership for member_user with the default 'Member' role."""
    membership = Membership.objects.create(
        user=member_user,
        charity=charity,
        status=Membership.Status.ACTIVE,
    )
    member_role = Role.objects.get(charity=charity, name="Member")
    RoleAssignment.objects.create(membership=membership, role=member_role)
    return membership


@pytest.fixture
def other_charity(db, make_user, seed_permissions):
    """A separate charity for cross-tenant isolation tests."""
    from apps.rbac.services import RBACService
    from apps.tenants.provisioning import add_owner

    other_owner = make_user(email="other-owner@example.org")
    charity = Charity.objects.create(
        name="Other Charity",
        slug="other-charity",
        created_by=other_owner,
    )
    RBACService.create_default_roles(charity)
    add_owner(charity, other_owner)
    return charity


def sign_in_id(user) -> uuid.UUID:
    """The one sign-in (refresh-token family) `auth_headers` names for a person. No family row is made for it."""
    return uuid.uuid5(uuid.NAMESPACE_URL, f"sign-in:{user.pk}")


def auth_headers(user) -> dict:
    """Authorization header with an access token of the person's one sign-in."""
    token, _ = create_access_token(user, sign_in_id(user))
    return {"Authorization": f"Bearer {token}"}
