from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, HttpUrl

from api.common_schemas import UpdateIn
from api.rbac.schemas import UserPermissionsOut
from api.utils import build_media_url


class CharityCreate(BaseModel):
    """A new organization, made by the platform admin."""

    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    owner_email: EmailStr
    default_locale: Literal["en", "tr"] = "en"
    # A code of the shared currency catalog; USD when not given.
    default_currency: str | None = Field(default=None, max_length=5)


class CharityOut(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str
    website: str
    email: str
    phone: str
    address: str
    logo: str = ""
    base_currency_code: str | None = None
    is_active: bool
    privacy_policy_url: str = ""
    timezone: str = "UTC"
    default_locale: str = "en"
    primary_color: str = ""
    created_at: datetime

    @classmethod
    def from_charity(cls, charity) -> "CharityOut":
        return cls(
            id=charity.id,
            name=charity.name,
            slug=charity.slug,
            description=charity.description,
            website=charity.website,
            email=charity.email,
            phone=charity.phone,
            address=charity.address,
            logo=build_media_url(charity.logo.url) if charity.logo else "",
            base_currency_code=charity.base_currency.code if charity.base_currency_id else None,
            is_active=charity.is_active,
            privacy_policy_url=charity.privacy_policy_url,
            timezone=charity.timezone,
            default_locale=charity.default_locale,
            primary_color=charity.primary_color,
            created_at=charity.created_at,
        )


class OwnerInvitationCreate(BaseModel):
    email: EmailStr


class CharityCreated(BaseModel):
    charity: CharityOut
    owner_email: str
    # True: the person had an account and is the owner now. False: they were invited by e-mail.
    owner_added: bool
    # Only while e-mail cannot be delivered: the invitation link to hand over by hand.
    invite_url: str | None = None


class CharityUpdate(UpdateIn):
    _non_null_fields = frozenset({"name", "timezone", "default_locale"})
    _null_to_empty_fields = frozenset(
        {"description", "website", "email", "phone", "address", "privacy_policy_url", "primary_color"}
    )

    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    website: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=254)
    phone: str | None = Field(default=None, max_length=20)
    address: str | None = None
    privacy_policy_url: HttpUrl | Literal[""] | None = None
    timezone: str | None = Field(default=None, max_length=64)
    default_locale: Literal["en", "tr"] | None = None
    # "#RRGGBB" or "" (product default).
    primary_color: str | None = Field(default=None, max_length=7)


class ModuleStateOut(BaseModel):
    """One module as the settings page shows it."""

    key: str
    # On right now (what the gate lets through).
    enabled: bool
    # The organization's own switch (the default unless changed); may be on while a requirement is off.
    chosen: bool
    default_on: bool
    requires: list[str]
    missing_requires: list[str]


class ModuleChoiceUpdate(BaseModel):
    enabled: bool


class MembershipTeamOut(BaseModel):
    id: str
    slug: str
    name: str
    icon: str
    color: str
    role: str
    is_lead: bool


class MembershipOut(BaseModel):
    id: UUID
    user_id: UUID
    user_email: str
    user_name: str
    charity_id: UUID
    status: str
    is_owner: bool
    joined_at: datetime
    roles: list[str]
    # Same order as `roles`; the members page assigns/unassigns by id.
    role_ids: list[UUID] = []
    teams: list[MembershipTeamOut] = []


class MembershipStatusUpdate(BaseModel):
    status: Literal["active", "suspended"]


class InvitationRegister(BaseModel):
    """Create an account from an invitation link (the e-mail comes from the invitation)."""

    first_name: str = Field(min_length=1, max_length=150)
    last_name: str = Field(default="", max_length=150)
    password: str = Field(max_length=256)


class InvitationCreate(BaseModel):
    email: EmailStr
    role_id: UUID | None = None


class InvitationOut(BaseModel):
    id: UUID
    email: str
    status: str
    role_id: UUID | None
    role_name: str = ""
    # `role_name` is a system role's code name (Member, Staff…): the app shows its own label.
    role_is_system: bool = False
    invited_by_name: str = ""
    created_at: datetime
    expires_at: datetime
    # Only right after (re)sending and only while e-mail cannot be delivered (`invitation_tokens.inviter_link`):
    # the link to hand over by hand. Lists never carry it.
    invite_url: str | None = None

    @classmethod
    def from_invitation(cls, invitation, *, invite_url: str | None = None) -> "InvitationOut":
        role = invitation.role if invitation.role_id else None
        return cls(
            id=invitation.id,
            email=invitation.email,
            status=invitation.status,
            role_id=invitation.role_id,
            role_name=role.name if role else "",
            role_is_system=bool(role and role.is_system),
            invited_by_name=invitation.inviter_name,
            created_at=invitation.created_at,
            expires_at=invitation.expires_at,
            invite_url=invite_url,
        )


class InvitationPreviewOut(BaseModel):
    """What the public acceptance page may show: no full e-mail. The id is a plain identifier (the link's token is
    the credential)."""

    id: UUID
    charity_name: str
    role_name: str = ""
    # A system role's code name (Member, Staff…): the page shows the e-mail's label for it.
    role_is_system: bool = False
    invited_by_name: str = ""
    email_hint: str
    has_account: bool = False
    # pending | accepted | expired (a pending invite past its date reads as expired)
    status: str
    expires_at: datetime
    # The organization's brand, only while the invitation can still be accepted.
    charity_logo: str = ""
    charity_color: str = ""


# ── Charity Profile ──


class PersonOut(BaseModel):
    user_id: UUID | None = None
    user_name: str = ""
    user_email: str = ""
    title: str = ""


class CharityProfileOut(BaseModel):
    city: str
    postcode: str
    country: str
    contact_person: PersonOut
    updated_at: datetime

    @classmethod
    def from_profile(cls, profile) -> "CharityProfileOut":
        person = profile.contact_person
        return cls(
            city=profile.city,
            postcode=profile.postcode,
            country=profile.country,
            contact_person=PersonOut(
                user_id=person.id if person else None,
                user_name=person.full_name if person else "",
                user_email=person.email if person else "",
                title=profile.contact_title,
            ),
            updated_at=profile.updated_at,
        )


class CharityProfileUpdate(UpdateIn):
    _null_to_empty_fields = frozenset({"city", "postcode", "country", "contact_title"})

    city: str | None = Field(default=None, max_length=255)
    postcode: str | None = Field(default=None, max_length=50)
    country: str | None = Field(default=None, max_length=255)
    contact_person_id: UUID | None = None
    contact_title: str | None = Field(default=None, max_length=255)


class CharityBootstrapOut(BaseModel):
    """`GET /charities/{id}/bootstrap`: what the app loads when it opens on an organization."""

    charity: CharityOut
    # Same fields as `GET /rbac/charities/{id}/my-permissions`.
    permissions: UserPermissionsOut
    # The modules that are on (keys of `apps.modules.catalog`).
    modules: list[str]
    # The bell's badge (`unread` of `GET /charities/{id}/notifications`).
    unread_notifications: int
