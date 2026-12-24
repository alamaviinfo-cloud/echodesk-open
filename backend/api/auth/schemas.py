from datetime import datetime
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Token(BaseModel):
    """The answer of a sign-in or refresh. The refresh token travels only in the HttpOnly cookie."""

    access_token: str
    access_token_expires: datetime
    refresh_token_expires: datetime


class _SignInPayload(BaseModel):
    """The claims of a signed-in person's token, all required and nothing else allowed."""

    model_config = ConfigDict(extra="forbid")

    sub: UUID
    # The user's token version when the token was issued.
    tv: int
    # The refresh-token family: one sign-in on one browser (api/auth/sessions.py).
    fam: UUID
    exp: int


class AccessPayload(_SignInPayload):
    token_type: Literal["access"]


class RefreshPayload(_SignInPayload):
    token_type: Literal["refresh"]
    # The family's generation this token belongs to.
    gen: int


class MeOut(BaseModel):
    id: str
    email: str
    first_name: str
    last_name: str
    full_name: str
    phone: str
    email_verified: bool = False
    two_factor_enabled: bool = False
    # Platform admins and organization owners without 2FA see a banner suggesting it.
    two_factor_recommended: bool = False
    # Platform admin: may create organizations.
    is_superuser: bool = False
    # The app's language chosen on the account; "" follows the organization's language.
    locale: str = ""


class MeUpdate(BaseModel):
    first_name: Optional[str] = Field(default=None, max_length=150)
    last_name: Optional[str] = Field(default=None, max_length=150)
    phone: Optional[str] = Field(default=None, max_length=20)
    locale: Optional[Literal["", "en", "tr", "ar"]] = None


class PasswordChange(BaseModel):
    current_password: str
    new_password: str


class PasswordResetRequest(BaseModel):
    email: str = Field(max_length=254)
    # Language of the e-mail: the web app sends the one the person is using. Empty: theirs, else the organization's.
    locale: str = ""


class PasswordResetConfirm(BaseModel):
    token: str = Field(max_length=512)
    password: str = Field(max_length=256)


class EmailVerificationRequest(BaseModel):
    locale: str = ""


class EmailVerificationConfirm(BaseModel):
    token: str = Field(max_length=512)


class EmailVerificationOut(BaseModel):
    email_verified: bool


class TwoFactorChallenge(BaseModel):
    """Answer of a sign-in when the account has 2FA: send the code with the ticket."""

    two_factor_required: bool = True
    ticket: str


class TwoFactorLogin(BaseModel):
    ticket: str = Field(max_length=512)
    # A 6-digit app code or a recovery code ("abcde-fghjk").
    code: str = Field(max_length=32)


class TwoFactorStatus(BaseModel):
    enabled: bool
    confirmed_at: datetime | None = None
    recovery_codes_left: int = 0
    # Platform admins and organization owners are encouraged (not forced) to turn it on.
    recommended: bool = False


class TwoFactorSetupIn(BaseModel):
    password: str = Field(max_length=256)


class TwoFactorSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class TwoFactorCodeIn(BaseModel):
    code: str = Field(max_length=32)


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]
    # Set when 2FA was just turned on: the other sessions ended, this one continues with these tokens.
    tokens: Optional[Token] = None
