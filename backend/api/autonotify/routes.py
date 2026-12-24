"""Automatic notifications: `/charities/{charity_id}/auto-notifications/…`.

Each rule is listed only while its own module is on. `autonotify.view` reads rules, previews,
settings and the send log; `autonotify.manage` changes rules and settings and sends a test to oneself. A scope
(`?scope=applications.form:<id>`) addresses one record's override.
"""

from datetime import datetime

from asgiref.sync import sync_to_async
from fastapi import APIRouter, Depends, Query, Response, status

from api.dependencies import get_charity_from_path, get_current_user, require_permission
from api.ratelimit import RateLimit

from . import services
from .schemas import LogPage, PreviewIn, PreviewOut, RuleOut, RuleUpdate, SettingsIn, SettingsOut, TestSent

router = APIRouter(prefix="/charities/{charity_id}/auto-notifications", tags=["autonotify"])

VIEW = Depends(require_permission("autonotify.view"))
MANAGE = Depends(require_permission("autonotify.manage"))
# "Send to me": a real mail to the requester's own address, a few per person.
TEST_SENDS = RateLimit("autonotify-test-send", limit=5, window_seconds=600)
SCOPE = Query(None, max_length=130, description='A record\'s override: "<record kind>:<id>"')


@router.get("/rules", response_model=list[RuleOut], dependencies=[VIEW])
async def list_rules(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    module: str | None = Query(None, max_length=40),
    record_kind: str | None = Query(None, max_length=60),
    scope: str | None = SCOPE,
):
    return await sync_to_async(services.list_rules_sync)(
        charity, user, module=module, record_kind=record_kind, scope=scope
    )


@router.get("/rules/{rule_key}", response_model=RuleOut, dependencies=[VIEW])
async def get_rule(
    rule_key: str, charity=Depends(get_charity_from_path), user=Depends(get_current_user), scope: str | None = SCOPE
):
    return await sync_to_async(services.get_rule_sync)(charity, user, rule_key, scope)


@router.patch("/rules/{rule_key}", response_model=RuleOut, dependencies=[MANAGE])
async def update_rule(
    rule_key: str,
    data: RuleUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    scope: str | None = SCOPE,
):
    return await sync_to_async(services.update_rule_sync)(
        charity, user, rule_key, scope, data.model_dump(exclude_unset=True)
    )


@router.delete("/rules/{rule_key}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[MANAGE])
async def reset_rule(
    rule_key: str, charity=Depends(get_charity_from_path), user=Depends(get_current_user), scope: str | None = SCOPE
):
    await sync_to_async(services.reset_rule_sync)(charity, user, rule_key, scope)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/rules/{rule_key}/preview", response_model=PreviewOut, dependencies=[VIEW])
async def preview_rule(
    rule_key: str,
    data: PreviewIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    scope: str | None = SCOPE,
):
    return await sync_to_async(services.preview_sync)(charity, user, rule_key, scope, data.model_dump())


@router.post(
    "/rules/{rule_key}/send-test",
    response_model=TestSent,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[MANAGE],
)
async def send_test(
    rule_key: str,
    data: PreviewIn,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    scope: str | None = SCOPE,
):
    await TEST_SENDS.enforce(str(user.id))
    return await sync_to_async(services.send_test_sync)(charity, user, rule_key, scope, data.model_dump())


@router.get("/settings", response_model=SettingsOut, dependencies=[VIEW])
async def get_settings(charity=Depends(get_charity_from_path)):
    return await sync_to_async(services.get_settings_sync)(charity)


@router.put("/settings", response_model=SettingsOut, dependencies=[MANAGE])
async def update_settings(data: SettingsIn, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    return await sync_to_async(services.update_settings_sync)(charity, user, data.model_dump())


@router.get("/log", response_model=LogPage, dependencies=[VIEW])
async def send_log(
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
    rule_key: str | None = Query(None, max_length=80),
    record_kind: str | None = Query(None, max_length=60),
    record_id: str | None = Query(None, max_length=64),
    channel: str | None = Query(None, pattern="^(email|bell)$"),
    send_status: str | None = Query(None, alias="status", pattern="^(deferred|queued|sent|skipped|failed)$"),
    reason: str | None = Query(None, max_length=16),
    since: datetime | None = None,
    until: datetime | None = None,
    page: int = Query(1, ge=1, le=10_000),
    page_size: int = Query(50, ge=1, le=200),
    scope: str | None = SCOPE,
):
    filters = {
        "scope": scope,
        "rule_key": rule_key,
        "record_kind": record_kind,
        "record_id": record_id,
        "channel": channel,
        "status": send_status,
        "reason": reason,
        "since": since,
        "until": until,
    }
    return await sync_to_async(services.log_sync)(charity, user, filters, page, page_size)
