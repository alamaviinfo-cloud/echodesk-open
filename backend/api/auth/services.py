from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt
from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from pydantic import ValidationError

from config import settings

from .schemas import AccessPayload, RefreshPayload

JWT_SECRET_KEY = settings.secret_key.get_secret_value()
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = settings.access_token_expire_minutes
REFRESH_TOKEN_EXPIRE_DAYS = settings.refresh_token_expire_days

user_model = get_user_model()


def normalize_email(email: str) -> str:
    return user_model.objects.normalize_email(email)


def find_user_by_email_sync(email: str):
    """The account for an address, ignoring case."""
    email = normalize_email(email)
    return user_model.objects.filter(email__iexact=email).first() if email else None


def _authenticate_sync(email: str, password: str):
    user = find_user_by_email_sync(email)
    if user is None:
        # Hash anyway so a missing account answers as slowly as a wrong password (no e-mail probing by timing).
        user_model().set_password(password)
        return None
    return user if user.check_password(password) else None


async def authenticate_user(email: str, password: str):
    # Password hashing is deliberately slow: keep it off the event loop.
    return await sync_to_async(_authenticate_sync)(email, password)


def _encode(claims: dict, token_type: str, lifetime: timedelta) -> tuple[str, datetime]:
    expire = datetime.now(timezone.utc) + lifetime
    payload = {**claims, "exp": expire, "token_type": token_type}
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM), expire


def _claims(user, family_id: UUID) -> dict:
    """What both tokens of a sign-in carry: the user, their current token version and the sign-in itself."""
    return {"sub": str(user.id), "tv": user.token_version, "fam": str(family_id)}


def create_access_token(user, family_id: UUID) -> tuple[str, datetime]:
    return _encode(_claims(user, family_id), "access", timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))


def create_refresh_token(user, family_id: UUID, generation: int) -> tuple[str, datetime]:
    claims = {**_claims(user, family_id), "gen": generation}
    return _encode(claims, "refresh", timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS))


def _decode(token: str, shape: type[AccessPayload] | type[RefreshPayload]):
    try:
        # The payload classes name every claim a token may carry, `token_type` included: a refresh token never opens
        # the API, an access token never mints new ones, and a token with any other claim is no sign-in at all.
        return shape(**jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM]))
    except jwt.PyJWTError, ValidationError:
        return None


def decode_token(token: str) -> AccessPayload | None:
    """An access token's payload; None for anything else."""
    return _decode(token, AccessPayload)


def decode_refresh_token(token: str) -> RefreshPayload | None:
    return _decode(token, RefreshPayload)


def is_current(payload: AccessPayload | RefreshPayload, user) -> bool:
    """False once the account signed out everywhere (password change/reset, 2FA on/off, …) after issuing."""
    return payload.tv == user.token_version
