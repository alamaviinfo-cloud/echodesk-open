from typing import Annotated
from uuid import UUID

from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from fastapi import APIRouter, Depends, File, HTTPException, Path, Request, Response, UploadFile, status

from api.dependencies import get_charity_from_path, get_current_user, is_admin, require_membership, require_permission
from api.ratelimit import RateLimit, client_ip
from api.uploads import accept, pipeline
from api.utils import build_media_url
from apps.rbac.services import RBACService
from apps.tenants import invitation_tokens, provisioning
from apps.tenants.models import Charity, Membership

from . import bootstrap, organization, services
from .schemas import (
    CharityBootstrapOut,
    CharityCreate,
    CharityCreated,
    CharityOut,
    CharityProfileOut,
    CharityProfileUpdate,
    CharityUpdate,
    InvitationCreate,
    InvitationOut,
    InvitationPreviewOut,
    InvitationRegister,
    MembershipOut,
    MembershipStatusUpdate,
    ModuleChoiceUpdate,
    ModuleStateOut,
    OwnerInvitationCreate,
)

router = APIRouter(prefix="/charities", tags=["charities"])


@router.get("", response_model=list[CharityOut])
async def list_my_charities(user=Depends(get_current_user)):
    charities = await services.get_user_charities(user)
    return [CharityOut.from_charity(c) for c in charities]


# ── Platform admin (superuser): open an organization, name its owner ──


def _created(charity, owner: provisioning.OwnerResult) -> CharityCreated:
    invitation = owner.invitation
    return CharityCreated(
        charity=CharityOut.from_charity(charity),
        owner_email=invitation.email if invitation else owner.membership.user.email,
        owner_added=invitation is None,
        invite_url=invitation_tokens.inviter_link(invitation) if invitation else None,
    )


def _create_sync(data: CharityCreate, admin) -> CharityCreated:
    try:
        created = provisioning.create_organization(
            name=data.name,
            owner_email=data.owner_email,
            created_by=admin,
            default_locale=data.default_locale,
            default_currency=data.default_currency,
        )
    except provisioning.PermissionsMissing:
        raise HTTPException(status_code=409, detail="error.tenants.permissions_not_seeded") from None
    except provisioning.SecondOrganizationClosed:
        raise HTTPException(status_code=403, detail="error.tenants.single_organization") from None
    except provisioning.UnknownCurrency:
        raise HTTPException(status_code=400, detail="error.tenants.unknown_currency") from None
    return _created(*created)


@router.post("", response_model=CharityCreated, status_code=status.HTTP_201_CREATED)
async def create_charity(data: CharityCreate, admin=Depends(is_admin)):
    """Open an organization and name its owner. The platform admin does not become a member. A second organization is
    refused unless the server allows several (`MULTIPLE_ORGANIZATIONS`)."""
    return await sync_to_async(_create_sync)(data, admin)


def _name_owner_sync(charity_id: UUID, email: str, admin) -> CharityCreated:
    charity = Charity.objects.select_related("base_currency").filter(id=charity_id).first()
    if charity is None:
        raise HTTPException(status_code=404, detail="error.charity.not_found")
    if provisioning.has_owner(charity):
        raise HTTPException(status_code=409, detail="error.tenants.has_owner")
    return _created(charity, provisioning.name_owner(charity, email, invited_by=admin))


@router.post("/{charity_id}/owner-invitation", response_model=CharityCreated)
async def invite_owner(charity_id: UUID, data: OwnerInvitationCreate, admin=Depends(is_admin)):
    """Name the owner of an organization that has none yet (the first invitation lapsed or went to a wrong address)."""
    return await sync_to_async(_name_owner_sync)(charity_id, data.email, admin)


@router.get(
    "/{charity_id}",
    response_model=CharityOut,
    dependencies=[Depends(require_membership())],
)
async def get_charity(charity=Depends(get_charity_from_path)):
    return CharityOut.from_charity(charity)


@router.get(
    "/{charity_id}/bootstrap",
    response_model=CharityBootstrapOut,
    dependencies=[Depends(require_membership())],
)
async def get_bootstrap(charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    """The app's startup context (organization, my permissions, modules, unread notifications)."""
    return await sync_to_async(bootstrap.bootstrap_sync)(charity, user)


@router.patch(
    "/{charity_id}",
    response_model=CharityOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def update_charity(data: CharityUpdate, charity=Depends(get_charity_from_path)):
    update_data = data.model_dump(exclude_unset=True)
    if "privacy_policy_url" in update_data:
        update_data["privacy_policy_url"] = str(update_data["privacy_policy_url"] or "")
    try:
        updated = await sync_to_async(organization.update_charity_sync)(charity.id, update_data)
    except organization.OrganizationError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from err
    return CharityOut.from_charity(updated)


LOGO_POLICY = pipeline.Policy(
    frozenset({"image/png", "image/jpeg", "image/webp"}),
    organization.MAX_LOGO_BYTES,
    too_large=("error.tenants.logo_too_large", 413),
    not_allowed=("error.tenants.logo_invalid_type", 400),
)


@router.post(
    "/{charity_id}/logo",
    response_model=CharityOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def upload_logo(file: UploadFile = File(...), charity=Depends(get_charity_from_path)):
    """PNG, JPEG or WebP, at most 2 MB."""
    upload = await accept(file, LOGO_POLICY)
    try:
        updated = await sync_to_async(organization.set_logo_sync)(charity.id, upload["content"])
    except organization.OrganizationError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from err
    return CharityOut.from_charity(updated)


@router.delete(
    "/{charity_id}/logo",
    response_model=CharityOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def delete_logo(charity=Depends(get_charity_from_path)):
    updated = await sync_to_async(organization.clear_logo_sync)(charity.id)
    return CharityOut.from_charity(updated)


# ── Modules (the organization's own on/off) ──


@router.get(
    "/{charity_id}/modules",
    response_model=list[ModuleStateOut],
    dependencies=[Depends(require_permission("charity.view"))],
)
async def list_modules(charity=Depends(get_charity_from_path)):
    return await sync_to_async(organization.list_module_states_sync)(charity.id)


@router.put(
    "/{charity_id}/modules/{module_key}",
    response_model=list[ModuleStateOut],
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def set_module_choice(module_key: str, data: ModuleChoiceUpdate, charity=Depends(get_charity_from_path)):
    """Turns a module on/off; answers every module, since switching one may switch off another."""
    try:
        return await sync_to_async(organization.set_module_choice_sync)(charity.id, module_key, data.enabled)
    except organization.OrganizationError as err:
        raise HTTPException(status_code=err.status_code, detail=err.code) from err


# ── Members ──


@router.get(
    "/{charity_id}/members",
    response_model=list[MembershipOut],
    dependencies=[Depends(require_permission("members.view"))],
)
async def list_members(charity=Depends(get_charity_from_path)):
    return await services.get_charity_members(charity)


async def _membership_or_404(charity, membership_id: UUID):
    membership = await Membership.objects.filter(id=membership_id, charity=charity).afirst()
    if not membership:
        raise HTTPException(status_code=404, detail="error.membership.not_found")
    return membership


def _raise(err: services.MembershipActionError):
    raise HTTPException(status_code=err.status_code, detail=err.code)


@router.patch(
    "/{charity_id}/members/{membership_id}",
    response_model=MembershipOut,
    dependencies=[Depends(require_permission("members.manage"))],
)
async def update_member_status(
    membership_id: UUID,
    data: MembershipStatusUpdate,
    charity=Depends(get_charity_from_path),
    user=Depends(get_current_user),
):
    membership = await _membership_or_404(charity, membership_id)
    try:
        await sync_to_async(services.set_member_status_sync)(user, charity, membership, data.status)
    except services.MembershipActionError as err:
        _raise(err)
    (member,) = await services.get_charity_members(charity, membership_id=membership.id)
    return member


@router.delete(
    "/{charity_id}/members/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("members.remove"))],
)
async def remove_member(membership_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)):
    membership = await _membership_or_404(charity, membership_id)
    try:
        await sync_to_async(services.remove_member_sync)(user, charity, membership)
    except services.MembershipActionError as err:
        _raise(err)


# ── Invitations ──
# Creating (or resending) an invitation e-mails the acceptance link (/invite/<token>): a random token kept only as a
# hash and carried only by the e-mail (`apps.tenants.invitation_tokens`). The invitation id opens nothing. Without
# e-mail delivery (no SMTP) the sender gets the link once in the answer (`invite_url`) to hand over.

InviteToken = Annotated[str, Path(min_length=16, max_length=128)]


@router.get(
    "/invitations/{token}",
    response_model=InvitationPreviewOut,
)
async def preview_invitation(token: InviteToken):
    """Public: the acceptance page shows who invited whom before sign-in."""
    invitation = await services.get_invitation_preview(token)
    if not invitation:
        raise HTTPException(status_code=404, detail="error.invitation.invalid_or_expired")
    state = services.invitation_state(invitation)
    charity = invitation.charity
    # The brand and whether an account exists only while the invitation can still be accepted: an old link from a
    # mailbox learns nothing more.
    is_open = state == "pending"
    has_account = await get_user_model().objects.filter(email__iexact=invitation.email).aexists() if is_open else False
    return InvitationPreviewOut(
        id=invitation.id,
        charity_name=invitation.charity.name,
        role_name=invitation.role.name if invitation.role_id else "",
        role_is_system=bool(invitation.role_id and invitation.role.is_system),
        invited_by_name=invitation.inviter_name,
        email_hint=services.mask_email(invitation.email),
        has_account=has_account,
        status=state,
        expires_at=invitation.expires_at,
        charity_logo=build_media_url(charity.logo.url) if charity.logo and is_open else "",
        charity_color=charity.primary_color if is_open else "",
    )


@router.get(
    "/{charity_id}/invitations",
    response_model=list[InvitationOut],
    dependencies=[Depends(require_permission("members.invite"))],
)
async def list_invitations(charity=Depends(get_charity_from_path)):
    return [InvitationOut.from_invitation(i) for i in await services.list_pending_invitations(charity)]


@router.post(
    "/{charity_id}/invitations",
    response_model=InvitationOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permission("members.invite"))],
)
async def create_invitation(
    data: InvitationCreate, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    if await services.is_active_member_email(charity, data.email):
        raise HTTPException(status_code=409, detail="error.invitation.already_member")
    try:
        invitation = await services.create_invitation(charity, data.email, role_id=data.role_id, invited_by=user)
    except services.MembershipActionError as err:
        _raise(err)
    invitation = await services.get_invitation_by_id(invitation.id)
    await services.send_invitation_email(invitation, hand_to_sender=True)
    return InvitationOut.from_invitation(invitation, invite_url=invitation_tokens.inviter_link(invitation))


# One address gets at most this many resent invitation e-mails an hour (no mailbox flooding).
INVITATION_RESENDS = RateLimit("invitation-resend", limit=5, window_seconds=3600)


@router.post(
    "/{charity_id}/invitations/{invitation_id}/resend",
    response_model=InvitationOut,
    dependencies=[Depends(require_permission("members.invite"))],
)
async def resend_invitation(
    invitation_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    """E-mail a pending invitation again, with a new link (the earlier one stops working). Without e-mail delivery
    the link comes back only under the `/link` rule (owner/Admin, a role they may hand out, never an ownership
    invitation)."""
    invitation = await services.get_pending_invitation(charity, invitation_id)
    if not invitation:
        raise HTTPException(status_code=404, detail="error.invitation.invalid_or_expired")
    await INVITATION_RESENDS.enforce(str(charity.id), invitation.email)
    link = await sync_to_async(services.resend_invitation_sync)(charity, invitation, user)
    return InvitationOut.from_invitation(invitation, invite_url=link)


# A new link to copy for one invitation: at most this many an hour per invitation.
INVITATION_LINKS = RateLimit("invitation-link", limit=10, window_seconds=3600)


@router.post(
    "/{charity_id}/invitations/{invitation_id}/link",
    response_model=InvitationOut,
    dependencies=[Depends(require_permission("members.invite"))],
)
async def fresh_invitation_link(
    invitation_id: UUID, charity=Depends(get_charity_from_path), user=Depends(get_current_user)
):
    """A new link for a pending invitation, to copy and hand over by hand: no e-mail, the earlier link stops working,
    `invite_url` carries it this once. Only the owner or an Admin."""
    if not await sync_to_async(RBACService.is_owner_or_admin)(user, charity):
        raise HTTPException(status_code=403, detail=services.LINK_ADMIN_ONLY)
    invitation = await services.get_pending_invitation(charity, invitation_id, include_ownership=False)
    if not invitation:
        raise HTTPException(status_code=404, detail="error.invitation.invalid_or_expired")
    await INVITATION_LINKS.enforce(str(charity.id), str(invitation.id))
    try:
        link = await sync_to_async(services.fresh_invitation_link_sync)(charity, invitation.id, user)
    except services.MembershipActionError as err:
        _raise(err)
    return InvitationOut.from_invitation(invitation, invite_url=link)


@router.delete(
    "/{charity_id}/invitations/{invitation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permission("members.invite"))],
)
async def revoke_invitation(invitation_id: UUID, charity=Depends(get_charity_from_path)):
    if not await services.revoke_invitation(charity, invitation_id):
        raise HTTPException(status_code=404, detail="error.invitation.invalid_or_expired")


@router.post("/invitations/{token}/accept")
async def accept_invitation(token: InviteToken, user=Depends(get_current_user)):
    matches = await services.invitation_email_matches(token, user)
    if matches is False:
        # Signed in with a different account than the one invited.
        raise HTTPException(status_code=403, detail="error.invitation.email_mismatch")
    membership = await services.accept_invitation(token, user)
    if not membership:
        raise HTTPException(status_code=400, detail="error.invitation.invalid_or_expired")
    return {"status": "accepted", "charity_id": str(membership.charity_id)}


@router.post("/invitations/{token}/register", status_code=status.HTTP_201_CREATED)
async def register_from_invitation(token: InviteToken, body: InvitationRegister, request: Request, response: Response):
    """No account yet: the invitation link is the credential, the account gets the invited e-mail."""
    from api.auth import sessions
    from api.auth.limits import INVITE_REGISTER_PER_IP

    await INVITE_REGISTER_PER_IP.enforce(client_ip(request))

    user, membership, error = await services.register_from_invitation(
        token, body.first_name, body.last_name, body.password
    )
    if error == "error.invitation.account_exists":
        raise HTTPException(status_code=409, detail=error)
    if error:
        raise HTTPException(status_code=400, detail=error)
    return {
        **sessions.deliver(response, await sessions.open_session(user)),
        "charity_id": str(membership.charity_id) if membership else None,
    }


# ── Charity Profile ──


@router.get(
    "/{charity_id}/profile",
    response_model=CharityProfileOut,
    dependencies=[Depends(require_permission("charity.view"))],
)
async def get_profile(charity=Depends(get_charity_from_path)):
    profile = await services.get_or_create_profile(charity)
    return CharityProfileOut.from_profile(profile)


@router.patch(
    "/{charity_id}/profile",
    response_model=CharityProfileOut,
    dependencies=[Depends(require_permission("charity.edit"))],
)
async def update_profile(data: CharityProfileUpdate, charity=Depends(get_charity_from_path)):
    profile = await services.update_profile(charity, data.model_dump(exclude_unset=True))
    return CharityProfileOut.from_profile(profile)
