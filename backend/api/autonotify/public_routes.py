"""Unsubscribe (no login): the signed link at the bottom of every reminder e-mail.

GET only shows whose reminders they are, so a link scanner opening it changes nothing; POST records the opt-out (also a
mail provider's one-click request, whose body is ignored). A bad link is a plain 404. It works even while the
organization is suspended: nobody has to keep getting its mail.
"""

from asgiref.sync import sync_to_async
from fastapi import APIRouter, HTTPException, Request

from api.ratelimit import RateLimit, client_ip
from apps.autonotify import optouts
from apps.autonotify.models import AutoNotifyOptOut
from apps.tenants.models import Charity

from .schemas import UnsubscribeOut

router = APIRouter(prefix="/public/auto-notifications/unsubscribe", tags=["autonotify"])

READS_PER_IP = RateLimit("autonotify-unsubscribe-read", limit=60, window_seconds=600)
WRITES_PER_IP = RateLimit("autonotify-unsubscribe", limit=20, window_seconds=600)
NOT_FOUND = "error.autonotify.invalid_link"


def _resolve_sync(token: str) -> tuple[Charity, str]:
    charity_id, digest = optouts.read_token(token) or (None, "")
    charity = Charity.objects.filter(id=charity_id).first() if charity_id else None
    if charity is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return charity, digest


def _info_sync(token: str) -> dict:
    charity, digest = _resolve_sync(token)
    done = AutoNotifyOptOut.objects.filter(charity=charity, address_hash=digest).exists()
    return {"charity_name": charity.name, "unsubscribed": done}


def _unsubscribe_sync(token: str) -> dict:
    charity, digest = _resolve_sync(token)
    optouts.opt_out(charity, digest)
    return {"charity_name": charity.name, "unsubscribed": True}


@router.get("/{token}", response_model=UnsubscribeOut)
async def unsubscribe_info(token: str, request: Request):
    await READS_PER_IP.enforce(client_ip(request))
    return await sync_to_async(_info_sync)(token)


@router.post("/{token}", response_model=UnsubscribeOut)
async def unsubscribe(token: str, request: Request):
    await WRITES_PER_IP.enforce(client_ip(request))
    return await sync_to_async(_unsubscribe_sync)(token)
