"""Creating an organization and naming its owner. Only the platform admin (Django superuser) does this: through
`POST /charities`, or on the server with the `create_organization` command. The admin gets no membership by it.

A server holds one organization. A second one needs the setting `MULTIPLE_ORGANIZATIONS=true`.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.accounts.models import User
from apps.rbac.models import Permission, Role, RoleAssignment
from apps.rbac.services import RBACService
from apps.tenants import invitation_tokens
from apps.tenants.models import Charity, Invitation, Membership
from config import settings

OWNER_INVITATION_DAYS = 30
DEFAULT_CURRENCY = "USD"
DEFAULT_BOARD = "General"

# slugify() drops dotless ı and friends; fold Turkish letters to ASCII first.
_TURKISH_TO_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


@dataclass(frozen=True)
class OwnerResult:
    """How the owner was named: an existing account became the owner at once, or an invitation was sent."""

    membership: Membership | None = None
    invitation: Invitation | None = None


def _unique_slug(name: str) -> str:
    base = slugify(name.translate(_TURKISH_TO_ASCII))[:240] or "organization"
    slug, n = base, 2
    while Charity.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    return slug


class UnknownCurrency(ValueError):
    """The asked currency is not in the shared catalog (`seed_currencies`)."""


class PermissionsMissing(Exception):
    """`seed_permissions` has not run: the system roles would be empty."""


class SecondOrganizationClosed(Exception):
    """This server already has its organization, and `MULTIPLE_ORGANIZATIONS` is off."""


def _ensure_allowed() -> None:
    """Call it inside the transaction that creates the organization. A closed organization counts too."""
    # Two first setups at the same moment: the second waits here, then sees the organization of the first.
    if Permission.objects.select_for_update().order_by("pk").first() is None:
        raise PermissionsMissing
    if not settings.multiple_organizations and Charity.objects.exists():
        raise SecondOrganizationClosed


def create_organization(
    *, name: str, owner_email: str, created_by: User | None = None, default_currency: str | None = None, **fields
) -> tuple[Charity, OwnerResult]:
    """An organization with its base currency, system roles, default teams, volunteer roles and task board, and its
    owner, all in one transaction.
    `default_currency` is a code of the shared catalog (USD when not given).
    `fields` are extra Charity fields (email, phone, default_locale)."""
    from apps.currencies.models import Currency
    from apps.tasks.models import TaskBoard
    from apps.teams.services import seed_default_teams
    from apps.volunteers.services import seed_default_volunteer_roles

    shared = Currency.objects.filter(charity__isnull=True, is_active=True)
    currency = shared.filter(code=(default_currency or DEFAULT_CURRENCY).strip().upper()).first()
    if currency is None and default_currency:
        raise UnknownCurrency(default_currency)
    with transaction.atomic():
        _ensure_allowed()
        charity = Charity.objects.create(
            name=name.strip(),
            slug=_unique_slug(name),
            created_by=created_by,
            base_currency=currency,
            **fields,
        )
        RBACService.create_default_roles(charity)
        seed_default_teams(charity)
        seed_default_volunteer_roles(charity)
        TaskBoard.objects.create(charity=charity, name=DEFAULT_BOARD, created_by=created_by)  # a task needs a board
        owner = name_owner(charity, owner_email, invited_by=created_by)
    return charity, owner


def name_owner(charity: Charity, email: str, *, invited_by: User | None = None) -> OwnerResult:
    """The person with this address becomes the owner: at once when they have an account, else by invitation."""
    email = User.objects.normalize_email(email)
    with transaction.atomic():
        Charity.objects.select_for_update().get(pk=charity.pk)  # one naming at a time
        # An owner invitation that went to another address must not make a second owner later.
        Invitation.objects.filter(charity=charity, grants_ownership=True, status=Invitation.Status.PENDING).exclude(
            email=email
        ).delete()
        user = User.objects.filter(email__iexact=email).first()
        if user is not None:
            return OwnerResult(membership=add_owner(charity, user, assigned_by=invited_by))
        return OwnerResult(invitation=_invite_owner(charity, email, invited_by))


def has_owner(charity: Charity) -> bool:
    return charity.memberships.filter(is_owner=True, status=Membership.Status.ACTIVE).exists()


def add_owner(charity: Charity, user: User, *, assigned_by: User | None = None) -> Membership:
    with transaction.atomic():
        membership, _ = Membership.objects.get_or_create(user=user, charity=charity)
        membership.is_owner = True
        membership.status = Membership.Status.ACTIVE
        membership.save(update_fields=["is_owner", "status"])
        RoleAssignment.objects.get_or_create(
            membership=membership, role=_owner_role(charity), defaults={"assigned_by": assigned_by or user}
        )
    return membership


def _owner_role(charity: Charity) -> Role:
    return Role.objects.get(charity=charity, name="Owner", is_system=True)


def _invite_owner(charity: Charity, email: str, invited_by: User | None) -> Invitation:
    """Create or refresh the owner invitation: a fresh link and a fresh 30-day window."""
    from apps.mailer.messages import queue_owner_invitation

    with transaction.atomic():
        invitation, _ = Invitation.objects.update_or_create(
            charity=charity,
            email=email,
            status=Invitation.Status.PENDING,
            grants_ownership=True,
            defaults={
                "invited_by": invited_by,
                "role": _owner_role(charity),
                "expires_at": timezone.now() + timedelta(days=OWNER_INVITATION_DAYS),
            },
        )
        # The previous link stops working. The admin sees the new one only while e-mail cannot be delivered
        # (`invitation_tokens.inviter_link`).
        invitation_tokens.issue(invitation, hand_to_sender=True)
        queue_owner_invitation(invitation)
    return invitation
