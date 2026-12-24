"""One organization never reaches another's rows, checked on every route of the API.

The route list comes from the app itself, so a new route joins these sweeps without anybody remembering it; a new id
that is not mapped to a model here fails `test_every_id_is_mapped`.

- Doors: every route under `/charities/{charity_id}` refuses someone who is not signed in, a stranger, the owner of
  another organization, a suspended member and the platform admin.
- Body ids: a write that names another organization's row is refused, the same write with an own row works.
- Path ids: another organization's row in the path is "not found" and stays as it was.
- Lists never show another organization's rows.
"""

import io
import uuid
import zipfile
from collections import defaultdict
from datetime import timedelta

import pytest
from asgiref.sync import sync_to_async
from django.apps import apps as django_apps
from django.core.files.base import ContentFile
from django.utils import timezone
from pydantic import SecretStr

from api.main import fastapi_app
from apps.modules.catalog import MODULE_KEYS
from tests.conftest import auth_headers, sign_in_id
from tests.isolation_helpers import (
    ID_FIELD,
    ModelFactory,
    body_model,
    build_body,
    discover_id_fields,
    file_fields,
    find_route,
    is_form,
    json_id,
    operations,
    path_params,
    set_field,
    snapshot,
)
from tests.people import switch_modules
from tests.upload_fixtures import PNG

pytestmark = pytest.mark.django_db(transaction=True)

PREFIXES = ("/charities/{charity_id}", "/rbac/charities/{charity_id}")

# Fields that look like ids and name no row.
NOT_A_REFERENCE = {
    "client_media_id",  # made by the phone, so a repeated upload is recognised
    "groups.id",  # the position of a block in a photo draft
}

BODY_MODELS = {
    "assessment_id": "assessments.HouseholdAssessment",
    "assigned_to_id": "tenants.Membership",
    "audience_role_ids": "rbac.Role",
    "audience_team_ids": "teams.Team",
    "based_on_id": "assessments.HouseholdAssessment",
    "beneficiary_id": "beneficiaries.Beneficiary",
    "blocked_by_id": "tasks.Task",
    "board_id": "tasks.TaskBoard",
    "collaborator_membership_ids": "tenants.Membership",
    "collector_ids": "accounts.User",
    "consent_id": "orphans.OrphanConsent",
    "contact_person_id": "accounts.User",
    "distributed_by_id": "tenants.Membership",
    "fields.id": "applications.ApplicationFormField",
    "folder_id": "files.FileFolder",
    "household_id": "beneficiaries.BeneficiaryHousehold",
    "label_ids": "tasks.TaskLabel",
    "member_assignee_ids": "tenants.Membership",
    "membership_id": "tenants.Membership",
    "notify_user_ids": "accounts.User",
    "orphan_id": "orphans.OrphanFile",
    "parent_id": "tasks.Task",
    "previous_member_id": "assessments.AssessmentMember",
    "responsible_id": "accounts.User",
    "responsible_worker_id": "accounts.User",
    "role_id": "rbac.Role",
    "round_id": "assessments.AssessmentRound",
    "section_id": "tasks.TaskSection",
    "section_ids": "tasks.TaskSection",
    "survey_id": "surveys.Survey",
    "task_id": "tasks.Task",
    "task_ids": "tasks.Task",
    "team_id": "teams.Team",
    "version_id": "surveys.SurveyVersion",
    "visit_id": "orphans.OrphanVisit",
    "volunteer_assignee_ids": "volunteers.Volunteer",
    "volunteer_id": "volunteers.Volunteer",
    "volunteer_role_id": "volunteers.VolunteerRole",
}
# Filters of a read that no request body has.
QUERY_MODELS = {
    "actor_id": "accounts.User",
    "before_id": "photo_import.PhotoImportDraft",
    "concern_id": "orphans.ProtectionConcern",
    "object_id": "beneficiaries.Beneficiary",
    "record_id": "volunteers.Volunteer",
    "request_id": "history.ChangeLog",
    "root_id": "beneficiaries.Beneficiary",
}
# (path fragment, field) where the name alone means something else.
BODY_OVERRIDES = {
    ("/tasks/{task_id}/assignees", "id"): "tenants.Membership",
    ("/tasks/bulk", "ids"): "tasks.Task",
    ("/notifications/mark-read", "ids"): "tasks.Notification",
    ("/files/bulk", "ids"): "files.CharityFile",
    ("/orphans/custom-fields/order", "ids"): "orphans.OrphanCustomField",
    ("/possible-roles", "role_id"): "volunteers.VolunteerRole",
    ("/folders", "parent_id"): "files.FileFolder",
}

PATH_MODELS = {
    "assessment_id": "assessments.HouseholdAssessment",
    "attachment_id": "tasks.TaskAttachment",
    "beneficiary_id": "beneficiaries.Beneficiary",
    "blocked_by_id": "tasks.Task",
    "board_id": "tasks.TaskBoard",
    "cert_id": "volunteers.VolunteerCertification",
    "comment_id": "tasks.TaskComment",
    "concern_id": "orphans.ProtectionConcern",
    "consent_id": "orphans.OrphanConsent",
    "decision_id": "orphans.OrphanDecision",
    "dist_id": "beneficiaries.Distribution",
    "document_id": "volunteers.VolunteerDocument",
    "draft_id": "photo_import.PhotoImportDraft",
    "entry_id": "history.ChangeLog",
    "fb_id": "beneficiaries.BeneficiaryFeedback",
    "file_id": "files.CharityFile",
    "folder_id": "files.FileFolder",
    "form_id": "applications.ApplicationForm",
    "goal_id": "orphans.OrphanGoal",
    "household_id": "beneficiaries.BeneficiaryHousehold",
    "invitation_id": "tenants.Invitation",
    "label_id": "tasks.TaskLabel",
    "language_id": "volunteers.VolunteerLanguage",
    "media_id": "orphans.OrphanMedia",
    "member_id": "teams.TeamMembership",
    "membership_id": "tenants.Membership",
    "note_id": "beneficiaries.BeneficiaryNote",
    "orphan_id": "orphans.OrphanFile",
    "ref_id": "volunteers.VolunteerReference",
    "response_id": "surveys.SurveyResponse",
    "role_id": "volunteers.VolunteerRole",
    "round_id": "assessments.AssessmentRound",
    "section_id": "tasks.TaskSection",
    "skill_id": "volunteers.VolunteerSkill",
    "slot_id": "volunteers.VolunteerAvailabilitySlot",
    "submission_id": "applications.ApplicationSubmission",
    "survey_id": "surveys.Survey",
    "target_id": "tenants.Membership",
    "task_id": "tasks.Task",
    "team_id": "teams.Team",
    "tm_id": "teams.VolunteerTeamMembership",
    "volunteer_id": "volunteers.Volunteer",
}
PATH_OVERRIDES = {
    ("/assessments/{assessment_id}/members/", "member_id"): "assessments.AssessmentMember",
    ("/assessments/imports/", "import_id"): "assessments.AssessmentImport",
    ("/orphans/imports/", "import_id"): "orphans.OrphanImport",
    ("/orphans/custom-fields/", "field_id"): "orphans.OrphanCustomField",
    ("/task-boards/{board_id}/custom-fields/", "field_id"): "tasks.TaskCustomField",
    ("/orphans/{orphan_id}/tasks/", "task_id"): "orphans.OrphanTask",
    ("/rbac/", "role_id"): "rbac.Role",
}
# Path parameters that are names, with a value that makes the URL valid.
PATH_NAMES = {
    "currency_code": "XTS",
    "doc_type": "birth_certificate",
    "filter_key": "monthly_food",
    "key": "field_worker",
    "kind": "member",
    "module_key": "surveys",
    "rule_key": "orphans.visit_due",
}


def _lookup(table, overrides, path, name):
    for (fragment, field), label in overrides.items():
        if field == name and fragment in path:
            return label
    return table.get(name)


def body_label(path, dotted):
    leaf = dotted.rsplit(".", 1)[-1]
    return _lookup(BODY_MODELS, BODY_OVERRIDES, path, dotted) or _lookup(BODY_MODELS, BODY_OVERRIDES, path, leaf)


def path_label(path, name):
    return _lookup(PATH_MODELS, PATH_OVERRIDES, path, name)


def model_of(label):
    return django_apps.get_model(label)


ORG_ROUTES = [(method, path) for method, path in operations(fastapi_app) if path.startswith(PREFIXES)]
BODY_CASES = [case for case in discover_id_fields(fastapi_app, PREFIXES) if case[2] not in NOT_A_REFERENCE]


# ── The sweeps see the whole API ─────────────────────────────────────────────


def test_the_sweep_sees_every_operation_of_the_api():
    """A walk that finds nothing would make every sweep below pass: compare it with the published schema."""
    documented = {
        (method.upper(), path) for path, methods in fastapi_app.openapi()["paths"].items() for method in methods
    }
    walked = set(operations(fastapi_app))
    assert walked == documented
    assert len(walked) > 300
    assert len(ORG_ROUTES) > 280
    assert len(BODY_CASES) > 80


def test_every_id_is_mapped():
    body = {f"{method} {path} {field}" for method, path, field, _ in BODY_CASES if not body_label(path, field)}
    in_path = {
        f"{path} {name}"
        for _, path in ORG_ROUTES
        for name in path_params(path)
        if name not in PATH_NAMES and name != "request_id" and not path_label(path, name)
    }
    assert not body | in_path, "map these ids: " + "\n".join(sorted(body | in_path))


# ── Doors ────────────────────────────────────────────────────────────────────


def _url(path, charity_id, value=lambda name: uuid.uuid4()):
    url = path.replace("{charity_id}", str(charity_id))
    for name in path_params(path):
        url = url.replace("{" + name + "}", str(PATH_NAMES.get(name) or value(name)))
    return "/api/v1" + url


@pytest.fixture
def everything_on(charity, other_charity):
    """Every module on in both organizations, so a refusal below comes from the access check and not from the gate."""
    for organization in (charity, other_charity):
        switch_modules(organization, **dict.fromkeys(MODULE_KEYS, True))


def _payload(route, resolve=lambda name: str(uuid.uuid4())) -> dict:
    """What a complete request to the route carries, so that no answer is only about a missing field."""
    model = body_model(route)
    if model is not None:
        return {"json": build_body(model, resolve)}
    if is_form(route):
        return {"files": {name: ("form.png", PNG, "image/png") for name in file_fields(route)} or None}
    return {}


async def _answers(client, charity_id, headers=None):
    for method, path in ORG_ROUTES:
        payload = _payload(find_route(fastapi_app, method, path))
        yield method, path, await client.request(method, _url(path, charity_id), headers=headers, **payload)


async def test_no_route_of_an_organization_opens_without_a_sign_in(client, charity, everything_on):
    """The same 401 for an organization that exists and one that does not: the answer tells nothing."""
    for charity_id in (charity.id, uuid.uuid4()):
        opened = [
            f"{m} {p} → {r.status_code}" async for m, p, r in _answers(client, charity_id) if r.status_code != 401
        ]
        assert not opened, "\n".join(opened)


# What the platform admin does to an organization: naming its first owner.
PLATFORM_ADMIN = {("POST", "/charities/{charity_id}/owner-invitation")}


async def test_every_route_of_an_organization_refuses_people_who_are_not_its_members(
    client, charity, other_charity, everything_on, make_user, outsider_user, member_membership, member_user
):
    def prepare():
        member_membership.status = member_membership.Status.SUSPENDED
        member_membership.is_owner = True  # even the owner's flag opens nothing while suspended
        member_membership.save()
        return make_user(email="platform@example.org", is_superuser=True, is_staff=True)

    platform_admin = await sync_to_async(prepare)()
    neighbour = other_charity.created_by
    opened = []
    for who, user in {
        "stranger": outsider_user,
        "owner of another organization": neighbour,
        "suspended member": member_user,
        "platform admin": platform_admin,
    }.items():
        async for method, path, answer in _answers(client, charity.id, auth_headers(user)):
            if user is platform_admin and (method, path) in PLATFORM_ADMIN:
                continue
            code = answer.json().get("detail") if answer.status_code == 403 else None
            if answer.status_code != 403 or code == "error.platform.module_disabled":
                opened.append(f"{who}: {method} {path} → {answer.status_code} {answer.text[:80]}")
    assert not opened, "\n".join(opened)


# The routes that ask only for an active membership, because each answers with the caller's own rows, with what
# everyone in the organization may know, or checks the record itself. A new route has to be put here on purpose.
C = "/charities/{charity_id}"
MEMBERS_WITHOUT_PERMISSION = {
    # What everyone in the organization may know: its card, the roles there are, the caller's own permissions.
    ("GET", C),
    ("GET", f"{C}/bootstrap"),
    ("GET", f"/rbac{C}/roles"),
    ("GET", f"/rbac{C}/my-permissions"),
    # The caller's own bells and settings.
    ("GET", f"{C}/notifications"),
    ("POST", f"{C}/notifications/mark-read"),
    ("GET", f"{C}/notification-preferences"),
    ("PUT", f"{C}/notification-preferences"),
    ("PUT", f"{C}/surveys/device"),
    # Surveys a person was named a collector of (each checks the survey).
    ("GET", f"{C}/surveys/mine"),
    ("POST", f"{C}/surveys/sync"),
    ("GET", f"{C}/surveys/{{survey_id}}/collect"),
    ("POST", f"{C}/surveys/{{survey_id}}/media"),
    ("POST", f"{C}/surveys/{{survey_id}}/responses"),
    # Undo of one's own change (checks the entry and the edit permission of its area).
    ("POST", f"{C}/history/{{entry_id}}/revert"),
    ("POST", f"{C}/history/requests/{{request_id}}/revert"),
}


async def test_a_member_without_permissions_reaches_only_the_reviewed_routes(client, charity, everything_on, make_user):
    from tests.people import member_with

    bare = await sync_to_async(member_with)(charity, make_user, "bare@example.org")
    reached = {(m, p) async for m, p, r in _answers(client, charity.id, auth_headers(bare)) if r.status_code != 403}
    assert reached == MEMBERS_WITHOUT_PERMISSION


# ── Rows of another organization ─────────────────────────────────────────────


def _open_orphan_section(user, *organizations) -> None:
    """The owner's sign-in with the children's section unlocked, so the sweep gets past the lock to the row check."""
    from apps.accounts.models import RefreshTokenFamily
    from apps.orphans.models import OrphanStepUp

    now = timezone.now()
    RefreshTokenFamily.objects.create(id=sign_in_id(user), user=user, expires_at=now + timedelta(days=1))
    for organization in organizations:
        OrphanStepUp.objects.create(
            user=user,
            charity=organization,
            session_ref=str(sign_in_id(user)),
            method="password",
            verified_at=now,
            expires_at=now + timedelta(minutes=15),
        )


def _id_of(label):
    return lambda own: json_id(own.get(model_of(label)).pk)


def _form_fields(_own):
    return [{"maps_to": name, "label": name} for name in ("first_name", "last_name", "email")]


def _import_template(_own):
    from api.assessments import importing

    return ("households.xlsx", importing.template_bytes(), "application/vnd.openxmlformats-officedocument")


# Values the generic builder cannot guess, for requests that have to work with an own row; a callable gets the own rows.
# Dotted names reach into nested objects.
EXTRA = {
    ("POST", f"{C}/tasks/bulk"): {"action": "move"},
    ("POST", f"{C}/files/bulk"): {"action": "move"},
    ("POST", f"{C}/surveys/sync"): {"responses.channel": "field"},
    ("POST", f"{C}/surveys/{{survey_id}}/responses"): {"channel": "field"},
    ("POST", f"{C}/surveys/{{survey_id}}/media"): {"client_media_id": str(uuid.uuid4()), "question_key": "q1"},
    ("POST", f"{C}/application-forms"): {
        "title": "Join us",
        "fields": _form_fields,
    },
    ("PATCH", f"{C}/application-forms/{{form_id}}"): {
        "fields": _form_fields,
    },
    ("POST", f"{C}/assessments"): {"household_id": _id_of("beneficiaries.BeneficiaryHousehold")},
    ("POST", f"{C}/assessments/{{assessment_id}}/members/{{member_id}}/resolve"): {
        "action": "link",
        "beneficiary_id": _id_of("beneficiaries.Beneficiary"),
    },
    ("POST", f"{C}/orphans"): {"household_id": _id_of("beneficiaries.BeneficiaryHousehold")},
    ("POST", f"{C}/orphans/{{orphan_id}}/visits"): {"kind": "reassessment"},
    ("POST", f"{C}/orphans/{{orphan_id}}/media"): {"kind": "drawing"},
    ("POST", f"{C}/orphans/{{orphan_id}}/proposals"): {"kind": "readmit", "note": "Came back"},
    ("POST", f"{C}/orphans/protection/{{concern_id}}/close"): {
        "reported_to_ministry": False,
        "ministry_report_reason": "Not needed",
    },
}
# The same for one field of a route; the files of a form are replaced here too.
EXTRA_FOR_FIELD = {
    ("POST", f"{C}/orphans", "household_id"): {"child": {"first_name": "Deniz"}},
    ("POST", f"{C}/orphans", "responsible_worker_id"): {"child": {"first_name": "Deniz"}},
    ("POST", f"{C}/orphans/photo-import/uploads", "round_id"): {"mode": "form"},
    ("POST", f"{C}/orphans/photo-import/uploads", "orphan_id"): {"mode": "document", "doc_type": "birth_certificate"},
}
EXTRA_FILES = {
    ("POST", f"{C}/assessments/import/preview"): _import_template,
    ("POST", f"{C}/assessments/import/commit"): _import_template,
}


def _rejected(answer) -> bool:
    return [result["status"] for result in answer["results"]] == ["rejected"]


# Bulk, reorder and device routes that answer 2xx and leave the other organization's id out, with what shows it.
LEFT_OUT = {
    ("POST", f"{C}/task-boards/{{board_id}}/reorder-sections", "section_ids"): None,
    ("POST", f"{C}/task-boards/{{board_id}}/reorder-tasks", "task_ids"): None,
    ("POST", f"{C}/tasks/bulk", "ids"): lambda answer: answer["affected"] == 0,
    ("POST", f"{C}/tasks/bulk", "section_id"): lambda answer: answer["affected"] == 0,
    ("POST", f"{C}/files/bulk", "ids"): lambda answer: answer["succeeded"] == [],
    ("POST", f"{C}/files/bulk", "folder_id"): lambda answer: answer["succeeded"] == [],
    ("POST", f"{C}/notifications/mark-read", "ids"): None,
    **{
        ("POST", f"{C}/surveys/sync", f"responses.{name}"): _rejected
        for name in ("survey_id", "version_id", "household_id", "beneficiary_id")
    },
    # The earlier row is looked up among the rows of the version the new one is based on; any other id is no row.
    ("POST", f"{C}/assessments", "members.previous_member_id"): lambda answer: answer["review_count"] == 0,
    # A form's question ids are looked up among its own questions only: an unknown one becomes a new question.
    ("POST", f"{C}/application-forms", "fields.id"): None,
    ("PATCH", f"{C}/application-forms/{{form_id}}", "fields.id"): None,
}
# States a route needs before it looks at the row it is given.
ROW_DEFAULTS = {
    "assessments.AssessmentMember": {"match_status": "review"},
    "files.CharityFile": {"file": lambda _own: ContentFile(PNG, name="picture.png")},
    # A draft is seen only by the person who uploaded it.
    "photo_import.PhotoImportDraft": {"created_by": lambda own: own.charity.created_by},
    "orphans.OrphanConsent": {"purpose": "image_use"},
    "orphans.ProtectionConcern": {
        "status": "open",
        "household": lambda own: own.get(model_of("beneficiaries.BeneficiaryHousehold")),
    },
    "beneficiaries.Beneficiary": {
        "household": lambda own: own.get(model_of("beneficiaries.BeneficiaryHousehold")),
    },
    "surveys.Survey": {"status": "open", "field_enabled": True, "internal_enabled": True, "link_beneficiary": True},
    "surveys.SurveyVersion": {"definition": {"sections": [], "questions": []}},
}


FOREIGN = "NEIGHBOUR"


@pytest.fixture
def rows(charity, other_charity, everything_on, owner_user, make_user, monkeypatch):
    """(own rows, rows of the other organization), with the owner's sign-in open for the children's section and photo
    import switched on (an upload only queues drafts: nothing is sent anywhere)."""
    from apps.photo_import.models import PhotoImportSettings
    from config import settings as app_settings

    monkeypatch.setattr(app_settings.ai, "api_key", SecretStr("not-a-real-key"))
    PhotoImportSettings.objects.create(charity=charity, enabled=True)
    _open_orphan_section(owner_user, charity)
    own = ModelFactory(charity, make_user, ROW_DEFAULTS)
    return own, ModelFactory(other_charity, make_user, ROW_DEFAULTS, mark=FOREIGN)


# Refusals that come from before the row check: a sweep that only met these would prove nothing.
TOO_EARLY = {
    "Not Found",
    "incomplete request",
    "error.auth.permission_denied",
    "error.orphans.step_up_required",
    "error.platform.module_disabled",
}


def _code(answer) -> str:
    detail = answer.json()["detail"]
    return detail if isinstance(detail, str) else "incomplete request"


def _request(method, path, resolve, own, field="") -> dict:
    """A complete request to the route, with own rows wherever it asks for one."""
    route = find_route(fastapi_app, method, path)
    payload = _payload(route, resolve)
    model = body_model(route)
    extra = {**EXTRA.get((method, path), {}), **EXTRA_FOR_FIELD.get((method, path, field), {})}
    for name, value in extra.items():
        value = value(own) if callable(value) else value
        if model is not None:
            set_field(payload["json"], model, name, value, resolve)
        else:
            payload.setdefault("data", {})[name] = value
    if (method, path) in EXTRA_FILES:
        payload["files"] = {"file": EXTRA_FILES[method, path](own)}
    return payload


def _path_variants(path) -> list[set[str]]:
    """Which path ids are the other organization's: each alone, then all of them (a consistent foreign address)."""
    names = [name for name in path_params(path) if path_label(path, name)]
    return [{name} for name in names] + ([set(names)] if len(names) > 1 else [])


# 2xx for any id that is not the organization's own: nothing was there to delete or list (the row check still runs).
NOTHING_THERE = {
    ("DELETE", f"{C}/households/{{household_id}}"),
    ("DELETE", f"{C}/distributions/{{dist_id}}"),
    ("DELETE", f"{C}/feedback/{{fb_id}}"),
    ("DELETE", f"{C}/volunteers/{{volunteer_id}}/possible-roles/{{role_id}}"),
    ("GET", f"{C}/tasks/by/{{kind}}/{{target_id}}"),
}

PATH_GROUPS = defaultdict(list)
for _method, _path in ORG_ROUTES:
    if _path_variants(_path):
        PATH_GROUPS[_path.split("/{charity_id}/")[1].split("/")[0]].append((_method, _path))


@pytest.mark.parametrize("group", sorted(PATH_GROUPS))
async def test_a_row_of_another_organization_in_the_path_is_not_found(client, charity, owner_user, rows, group):
    own, foreign = rows
    problems = []

    def prepare(method, path, theirs):
        def value(name):
            factory = foreign if name in theirs else own
            return json_id(factory.get(model_of(path_label(path, name))).pk)

        def resolve(name):
            return json_id(own.get(model_of(body_label(path, name))).pk)

        url = _url(path, charity.id, value)
        targets = [foreign.get(model_of(path_label(path, name))) for name in sorted(theirs)]
        return url, _request(method, path, resolve, own), targets, [snapshot(row) for row in targets]

    for method, path in PATH_GROUPS[group]:
        for theirs in _path_variants(path):
            url, payload, targets, before = await sync_to_async(prepare)(method, path, theirs)
            answer = await client.request(method, url, headers=auth_headers(owner_user), **payload)
            case = f"{method} {path} {sorted(theirs)} → {answer.status_code} {answer.text[:120]}"
            if await sync_to_async(lambda rows=targets: [snapshot(row) for row in rows])() != before:
                problems.append(f"CHANGED {case}")
            if (method, path) in NOTHING_THERE and answer.status_code in (200, 204):
                continue
            if answer.status_code != 404 or _code(answer) in TOO_EARLY:
                problems.append(case)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    ("method", "path", "field", "where"),
    BODY_CASES,
    ids=[f"{method} {path} {field}" for method, path, field, _ in BODY_CASES],
)
async def test_a_row_of_another_organization_in_a_request_is_refused(
    client, charity, owner_user, rows, method, path, field, where
):
    own, foreign = rows
    route = find_route(fastapi_app, method, path)
    target = model_of(body_label(path, field))

    def prepare():
        used = {model_of(path_label(path, name)) for name in path_params(path) if name not in PATH_NAMES}
        url = _url(path, charity.id, lambda name: json_id(own.get(model_of(path_label(path, name))).pk))
        mine = own.make(target, remember=False) if target in used else own.get(target)
        theirs = foreign.get(target)
        return url, mine, theirs, snapshot(theirs)

    def request_with(row):
        def resolve(name):
            return json_id(own.get(model_of(body_label(path, name))).pk)

        payload = _request(method, path, resolve, own, field)
        if where == "body":
            set_field(payload["json"], body_model(route), field, json_id(row.pk), resolve)
        elif where == "form":
            payload.setdefault("data", {})[field] = str(row.pk)
        else:
            payload["params"] = {field: str(row.pk)}
        return payload

    headers = auth_headers(owner_user)
    url, mine, theirs, before = await sync_to_async(prepare)()
    probe = await client.request(method, url, headers=headers, **await sync_to_async(request_with)(theirs))
    assert await sync_to_async(snapshot)(theirs) == before, "the other organization's row was changed"
    if (method, path, field) in LEFT_OUT:
        shown = LEFT_OUT[method, path, field]
        assert shown is None or shown(probe.json()), probe.text[:200]
    else:
        assert 400 <= probe.status_code < 500, f"accepted: {probe.status_code} {probe.text[:200]}"
        assert _code(probe) not in TOO_EARLY, probe.text[:200]
    control = await client.request(method, url, headers=headers, **await sync_to_async(request_with)(mine))
    assert control.status_code < 400, f"the same request with an own row: {control.status_code} {control.text[:300]}"


async def test_a_phone_sync_refuses_rows_of_another_organization(client, charity, owner_user, rows):
    """The queue of a phone is a list of plain objects, so the sweep above cannot see the ids in it."""
    own, foreign = rows
    labels = {
        "round_id": "assessments.AssessmentRound",
        "household_id": "beneficiaries.BeneficiaryHousehold",
    }

    def ids(factory, names):
        return {name: json_id(factory.get(model_of(labels[name])).pk) for name in names}

    def items():
        mine = ids(own, ("round_id", "household_id"))
        member = {
            "given_name": "Deniz",
            "beneficiary_id": json_id(foreign.get(model_of("beneficiaries.Beneficiary")).pk),
        }
        broken = [ids(foreign, [name]) for name in labels] + [{"members": [member]}]
        return [{"client_uuid": str(uuid.uuid4()), **mine, **extra} for extra in ({}, *broken)]

    sent = await sync_to_async(items)()
    answer = await client.post(
        f"/api/v1/charities/{charity.id}/assessments/sync", json={"items": sent}, headers=auth_headers(owner_user)
    )
    assert answer.status_code == 200
    results = answer.json()["results"]
    assert [result["status"] for result in results] == ["created", "rejected", "rejected", "rejected"]


# ── Lists, files and exports ─────────────────────────────────────────────────

READS = [path for method, path in ORG_ROUTES if method == "GET"]
# What these reads ask for in the query.
READ_PARAMS = {
    f"{C}/orphans/visit-plan": {"start": "2030-01-07", "end": "2030-01-13"},
    f"{C}/survey-responses": {"household_id": _id_of("beneficiaries.BeneficiaryHousehold")},
    f"{C}/application-forms/catalog": {"kind": "volunteer"},
    f"{C}/application-forms/templates": {"kind": "volunteer"},
    f"{C}/applications/export.csv": {"kind": "volunteer"},
}


def _text(answer) -> str:
    """The answer as text; a spreadsheet is unpacked first."""
    if not answer.content.startswith(b"PK"):
        return answer.text
    with zipfile.ZipFile(io.BytesIO(answer.content)) as archive:
        return "".join(archive.read(name).decode("utf-8", "replace") for name in archive.namelist())


async def test_no_read_shows_a_row_of_another_organization(client, charity, owner_user, rows):
    """Every GET with own ids answers, and shows nothing of the other organization; also with one of its ids in each id
    filter."""
    own, foreign = rows
    labels = sorted({*BODY_MODELS.values(), *BODY_OVERRIDES.values(), *PATH_MODELS.values(), *PATH_OVERRIDES.values()})

    def prepare():
        theirs = {label: json_id(foreign.get(model_of(label)).pk) for label in labels}
        reads = []
        for path in READS:
            url = _url(path, charity.id, lambda name, path=path: json_id(own.get(model_of(path_label(path, name))).pk))
            params = {k: v(own) if callable(v) else v for k, v in READ_PARAMS.get(path, {}).items()}
            reads.append((path, url, params))
        return theirs, reads

    theirs, reads = await sync_to_async(prepare)()
    foreign_ids = {pk for pk in theirs.values() if isinstance(pk, str)}
    assert len(foreign_ids) > 40
    problems = []
    for path, url, params in reads:
        route = find_route(fastapi_app, "GET", path)
        filters = [p.name for p in route.dependant.query_params if ID_FIELD.search(p.name)]
        for name in (None, *filters):
            value = theirs[QUERY_MODELS.get(name) or body_label(path, name)] if name else None
            sent = {**params, name: value} if name else params
            answer = await client.get(url, params=sent, headers=auth_headers(owner_user))
            text = _text(answer)
            shown = FOREIGN in text or any(pk in text for pk in foreign_ids if pk != value)
            if shown or answer.status_code >= 500 or (name is None and answer.status_code not in (200, 307)):
                problems.append(f"{path} ?{name} → {answer.status_code} {text[:200]}")
    assert not problems, "\n".join(problems)
