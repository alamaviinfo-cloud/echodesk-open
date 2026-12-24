from datetime import timedelta

from asgiref.sync import sync_to_async
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.mailer import messages
from apps.rbac import grants
from apps.rbac.models import AuditLog, Role, RoleAssignment
from apps.rbac.services import RBACService
from apps.tenants import invitation_tokens
from apps.tenants.models import Charity, CharityProfile, Invitation, Membership
from apps.tenants.provisioning import add_owner

INVITATION_DAYS = 7


async def get_user_charities(user) -> list[Charity]:
    memberships = Membership.objects.filter(user=user, status=Membership.Status.ACTIVE)
    return [m.charity async for m in memberships.select_related("charity", "charity__base_currency")]


async def get_charity_members(charity: Charity, membership_id=None) -> list[dict]:
    members = []
    queryset = Membership.objects.filter(charity=charity)
    if membership_id is not None:
        queryset = queryset.filter(id=membership_id)
    async for m in queryset.select_related("user"):
        assignments = [ra async for ra in m.role_assignments.select_related("role")]
        roles = [ra.role.name for ra in assignments]
        role_ids = [ra.role.id for ra in assignments]
        teams = [
            {
                "id": str(tm.team.id),
                "slug": tm.team.slug,
                "name": tm.team.name,
                "icon": tm.team.icon,
                "color": tm.team.color,
                "role": tm.role,
                "is_lead": tm.is_lead,
            }
            async for tm in m.team_memberships.select_related("team").order_by("team__sort_order", "team__name")
        ]
        members.append(
            {
                "id": m.id,
                "user_id": m.user.id,
                "user_email": m.user.email,
                "user_name": m.user.full_name,
                "charity_id": charity.id,
                "status": m.status,
                "is_owner": m.is_owner,
                "joined_at": m.joined_at,
                "roles": roles,
                "role_ids": role_ids,
                "teams": teams,
            }
        )
    return members


class MembershipActionError(Exception):
    """A member/invitation action the caller may not perform; `code` is the API error code."""

    def __init__(self, code: str, status_code: int = 400):
        super().__init__(code)
        self.code = code
        self.status_code = status_code


async def create_invitation(charity: Charity, email: str, *, role_id=None, invited_by) -> Invitation:
    """Create (or refresh) a pending invitation for `email`.

    Re-inviting the same address reuses its pending invitation with the new role and a fresh window instead of piling
    up duplicates. The platform admin's ownership invitation is never reused (it would hand this inviter's role choice,
    and their copy of the link, an invitation that makes its taker the owner): a separate one is made instead.
    """
    email = email.strip().lower()
    role = None
    if role_id:
        role = await Role.objects.filter(id=role_id, charity=charity).afirst()
        if role is None:
            raise MembershipActionError("error.role.not_found", 404)
    await sync_to_async(_ensure_may_invite_with)(charity, role, invited_by)
    values = {"role": role, "invited_by": invited_by, "expires_at": timezone.now() + timedelta(days=INVITATION_DAYS)}
    existing = (
        await Invitation.objects.filter(
            charity=charity, email__iexact=email, status=Invitation.Status.PENDING, grants_ownership=False
        )
        .order_by("-created_at")
        .afirst()
    )
    if existing is None:
        return await Invitation.objects.acreate(charity=charity, email=email, **values)
    for field, value in values.items():
        setattr(existing, field, value)
    await existing.asave(update_fields=list(values))
    return existing


def _default_role(charity: Charity) -> Role | None:
    return Role.objects.filter(charity=charity, is_default=True).first()


def _ensure_may_invite_with(charity: Charity, role: Role | None, invited_by) -> None:
    """The role the invited person will get (the given one, else the default) must be one the inviter may hand out."""
    role = role or _default_role(charity)
    if role is None:
        return
    try:
        grants.ensure_may_hand_out(invited_by, role)
    except grants.RoleChangeRefused as refusal:
        raise MembershipActionError(refusal.code, 403) from None


async def is_active_member_email(charity: Charity, email: str) -> bool:
    return await Membership.objects.filter(
        charity=charity, user__email__iexact=email, status=Membership.Status.ACTIVE
    ).aexists()


async def list_pending_invitations(charity: Charity) -> list[Invitation]:
    """Invitations still waiting for an answer (expired ones are left out)."""
    return [
        inv
        async for inv in Invitation.objects.filter(
            charity=charity,
            status=Invitation.Status.PENDING,
            expires_at__gt=timezone.now(),
        ).select_related("role", "invited_by")
    ]


async def revoke_invitation(charity: Charity, invitation_id) -> bool:
    """Delete a pending invitation so its link stops working."""
    deleted, _ = await Invitation.objects.filter(
        id=invitation_id, charity=charity, status=Invitation.Status.PENDING
    ).adelete()
    return deleted > 0


async def get_pending_invitation(
    charity: Charity, invitation_id, *, include_ownership: bool = True
) -> Invitation | None:
    """An invitation of `charity` still waiting for an answer, with what its e-mail shows loaded.
    `include_ownership=False` leaves out an ownership invitation (the platform admin's, never handed over by hand)."""
    queryset = Invitation.objects.select_related("charity", "role", "invited_by").filter(
        id=invitation_id,
        charity=charity,
        status=Invitation.Status.PENDING,
        expires_at__gt=timezone.now(),
    )
    if not include_ownership:
        queryset = queryset.filter(grants_ownership=False)
    return await queryset.afirst()


LINK_ADMIN_ONLY = "error.invitation.link_admin_only"


def fresh_invitation_link_sync(charity: Charity, invitation_id, actor) -> str:
    """A new link to copy for a pending invitation (no e-mail; the earlier link stops working), only for a
    role `actor` may hand out (403 `MembershipActionError`). The caller checked `RBACService.is_owner_or_admin` first.

    The invitation is read again under its row lock, so one answered, revoked or expired in the meantime gives 404
    and two requests at once each hand out a link that was current when made."""
    with transaction.atomic():
        invitation = (
            Invitation.objects.select_for_update(of=("self",))  # role is nullable: lock only the invitation row
            .select_related("role")
            .filter(
                id=invitation_id,
                charity=charity,
                status=Invitation.Status.PENDING,
                grants_ownership=False,
                expires_at__gt=timezone.now(),
            )
            .first()
        )
        if invitation is None:
            raise MembershipActionError("error.invitation.invalid_or_expired", 404)
        _ensure_may_invite_with(charity, invitation.role, actor)
        return invitation_tokens.fresh_link(invitation)


def may_take_link_sync(charity: Charity, invitation: Invitation, actor) -> bool:
    """Whether `actor` may be shown a pending invitation's link: the same rule as a new link to copy. The owner or an
    Admin, a role they may hand out, never an ownership invitation."""
    if invitation.grants_ownership or not RBACService.is_owner_or_admin(actor, charity):
        return False
    try:
        _ensure_may_invite_with(charity, invitation.role, actor)
    except MembershipActionError:
        return False
    return True


def resend_invitation_sync(charity: Charity, invitation: Invitation, actor) -> str | None:
    """E-mail a pending invitation again with a new link; the link comes back (no e-mail delivery) only to whom
    `may_take_link_sync` allows."""
    send_invitation_email_sync(invitation, hand_to_sender=may_take_link_sync(charity, invitation, actor))
    return invitation_tokens.inviter_link(invitation)


def send_invitation_email_sync(invitation: Invitation, *, hand_to_sender: bool = False) -> str:
    """A fresh link token (the previous link stops working) and the e-mail that carries it (owner wording for an
    ownership invite); charity, role, invited_by loaded. Returns the plain token; `hand_to_sender` when the caller
    answers with `invitation_tokens.inviter_link`."""
    token = invitation_tokens.issue(invitation, hand_to_sender=hand_to_sender)
    queue = messages.queue_owner_invitation if invitation.grants_ownership else messages.queue_staff_invitation
    queue(invitation)
    return token


async def send_invitation_email(invitation: Invitation, *, hand_to_sender: bool = False) -> str:
    return await sync_to_async(send_invitation_email_sync)(invitation, hand_to_sender=hand_to_sender)


def _by_token(token: str):
    """The invitations a link's token names (none for a malformed token)."""
    lookup = invitation_tokens.lookup(token)
    return Invitation.objects.filter(**lookup) if lookup else Invitation.objects.none()


async def get_invitation_preview(token: str) -> Invitation | None:
    return await _by_token(token).select_related("charity", "role", "invited_by").afirst()


async def get_invitation_by_id(invitation_id) -> Invitation | None:
    return await Invitation.objects.select_related("charity", "role", "invited_by").filter(id=invitation_id).afirst()


def invitation_state(invitation: Invitation) -> str:
    """pending | accepted | declined | expired — a pending invite past its date reads as expired."""
    if invitation.status == Invitation.Status.PENDING and invitation.expires_at < timezone.now():
        return Invitation.Status.EXPIRED
    return invitation.status


def mask_email(email: str) -> str:
    """'ayse@example.org' → 'a***@example.org': enough to recognise, not to harvest."""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}" if domain else "***"


async def invitation_email_matches(token: str, user) -> bool | None:
    """None when the link names no invitation; otherwise whether it was sent to `user`'s address."""
    invitation = await _by_token(token).afirst()
    if invitation is None:
        return None
    return invitation.email.strip().lower() == (user.email or "").strip().lower()


class _JoinRefused(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _register_from_invitation_sync(token: str, first_name: str, last_name: str, password: str):
    """Create the invited person's account and join them, in one transaction on the invitation's locked row: a
    link replaced or answered in the meantime creates nothing. Returns (user, membership, error_code)."""
    User = get_user_model()
    try:
        with transaction.atomic():
            invitation = _by_token(token).select_for_update(of=("self",)).select_related("charity", "role").first()
            if invitation is None or invitation_state(invitation) != Invitation.Status.PENDING:
                raise _JoinRefused("error.invitation.invalid_or_expired")
            if User.objects.filter(email__iexact=invitation.email).exists():
                raise _JoinRefused("error.invitation.account_exists")
            candidate = User(email=invitation.email, first_name=first_name.strip(), last_name=last_name.strip())
            try:
                validate_password(password, candidate)
            except ValidationError:
                raise _JoinRefused("error.auth.weak_password") from None
            # An e-mailed link reached this address, so signing up through it verifies the e-mail; a link handed to
            # the sender (`link_handed_out`) proves nothing about the mailbox, so that account starts unverified and
            # verifies the usual way (`/auth/verify-email/request`).
            user = User.objects.create_user(
                email=invitation.email,
                password=password,
                first_name=first_name.strip(),
                last_name=last_name.strip(),
                email_verified_at=None if invitation.link_handed_out else timezone.now(),
            )
            membership = _join_sync(invitation, user, token_hash=invitation.token_hash)
            if membership is None:
                raise _JoinRefused("error.invitation.invalid_or_expired")
    except _JoinRefused as refusal:
        return None, None, refusal.code
    return user, membership, None


async def register_from_invitation(token: str, first_name: str, last_name: str, password: str):
    return await sync_to_async(_register_from_invitation_sync)(token, first_name, last_name, password)


async def accept_invitation(token: str, user) -> Membership | None:
    invitation = (
        await _by_token(token)
        .select_related("charity", "role")
        .filter(email__iexact=user.email, status="pending")
        .afirst()
    )

    if not invitation:
        return None

    if invitation.expires_at < timezone.now():
        invitation.status = Invitation.Status.EXPIRED
        await invitation.asave(update_fields=["status"])
        return None

    # Joined and marked accepted in one transaction, on the invitation as locked there, and only
    # while it still carries this link (a new link made since the lookup above wins).
    return await sync_to_async(_join_sync)(invitation, user, token_hash=invitation.token_hash)


def _join_sync(invitation: Invitation, user, *, token_hash: str) -> Membership | None:
    """The invited person joins (or an existing membership takes the invitation's role) and the invitation is marked
    accepted. None when it is no longer pending.

    The invitation is read again under a row lock and its role taken from that row, never from the copy the caller read
    earlier. `token_hash`: the link the person came through must still be the invitation's current one (a link replaced
    after it was looked up joins nobody)."""
    with transaction.atomic():
        invitation = (
            Invitation.objects.select_for_update(of=("self",))  # role is nullable: lock only the invitation row
            .select_related("charity", "role")
            .filter(pk=invitation.pk, status=Invitation.Status.PENDING, token_hash=token_hash)
            .first()
        )
        if invitation is None:
            return None
        charity = invitation.charity
        # An existing membership keeps its status: a staff invitation does not lift a suspension.
        membership, _ = Membership.objects.get_or_create(user=user, charity=charity)
        role = invitation.role or _default_role(charity)
        if role is not None:
            RoleAssignment.objects.get_or_create(membership=membership, role=role)
        if invitation.grants_ownership:
            membership = add_owner(charity, user)
        invitation.status = Invitation.Status.ACCEPTED
        invitation.save(update_fields=["status"])
    return membership


# ── Member administration ──


def _member_level(membership: Membership) -> int:
    levels = membership.role_assignments.values_list("role__hierarchy_level", flat=True)
    return max(levels, default=-1)


def _guard_member_action(actor, charity: Charity, membership: Membership) -> None:
    """Shared rules for suspending and removing: never the owner, never yourself,
    never someone at or above your own level (unless you are the owner)."""
    if membership.is_owner:
        raise MembershipActionError("error.membership.cannot_modify_owner", 400)
    if membership.user_id == actor.id:
        raise MembershipActionError("error.membership.cannot_modify_self", 400)
    if RBACService.is_owner(actor, charity):
        return
    if _member_level(membership) >= RBACService.get_highest_hierarchy_level(actor, charity):
        raise MembershipActionError("error.role.hierarchy_violation", 403)


def set_member_status_sync(actor, charity: Charity, membership: Membership, status: str) -> None:
    """Suspend (access stops at once, history stays) or reactivate a member."""
    _guard_member_action(actor, charity, membership)
    if membership.status == status:
        return
    suspended = status == Membership.Status.SUSPENDED
    with transaction.atomic():
        membership.status = status
        membership.save(update_fields=["status"])
        AuditLog.objects.create(
            charity=charity,
            actor=actor,
            action=AuditLog.Action.MEMBER_SUSPENDED if suspended else AuditLog.Action.MEMBER_ACTIVATED,
            target_user_id=membership.user_id,
        )


def remove_member_sync(actor, charity: Charity, membership: Membership) -> None:
    """Delete the membership with what hangs on it (role assignments, team seats). Suspending keeps all of it."""
    _guard_member_action(actor, charity, membership)
    with transaction.atomic():
        AuditLog.objects.create(
            charity=charity,
            actor=actor,
            action=AuditLog.Action.MEMBER_REMOVED,
            target_user_id=membership.user_id,
            details={"membership_id": str(membership.pk)},
        )
        membership.delete()


# ── Charity Profile ──


async def get_or_create_profile(charity: Charity) -> CharityProfile:
    profile = await CharityProfile.objects.filter(charity=charity).select_related("contact_person").afirst()
    return profile or await CharityProfile.objects.acreate(charity=charity)


async def update_profile(charity: Charity, data: dict) -> CharityProfile:
    from api.scoping import ensure_member_users

    await ensure_member_users(charity.id, [data.get("contact_person_id")])
    profile = await get_or_create_profile(charity)
    for field, value in data.items():
        setattr(profile, field, value)
    await profile.asave()
    # Read again with the new contact person.
    return await get_or_create_profile(charity)
