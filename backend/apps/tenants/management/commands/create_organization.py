"""Create an organization and name its owner.

    manage.py create_organization --name "Example Aid" --owner-email owner@example.org

Someone who already has an account becomes the owner at once; anyone else gets an invitation by e-mail. While the server
cannot deliver e-mail, the invitation link is printed instead. `--slug` names an existing organization: its owner is
named (or invited again, with a new link) and nothing is created. One that has an owner needs `--add-owner` too: an
owner sees everything, protection records included.

A server holds one organization; `MULTIPLE_ORGANIZATIONS=true` allows more. No password is asked for or printed: the
owner chooses one through the invitation link.
"""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email

from apps.tenants import invitation_tokens, provisioning
from apps.tenants.models import Charity
from apps.tenants.organization import LOCALES


class Command(BaseCommand):
    help = "Create an organization with its system roles and name its owner (or invite them)."

    def add_arguments(self, parser):
        target = parser.add_mutually_exclusive_group(required=True)
        target.add_argument("--name", help="Name of the new organization.")
        target.add_argument("--slug", help="An existing organization: only name or invite its owner.")
        parser.add_argument("--owner-email", required=True)
        parser.add_argument(
            "--add-owner", action="store_true", help="With --slug: add an owner although the organization has one."
        )
        parser.add_argument("--locale", choices=LOCALES, default="en", help="Language of the new organization.")
        parser.add_argument("--currency", help="Currency code of the new organization (default: USD).")

    def handle(self, *args, name, slug, owner_email, locale, currency=None, add_owner=False, **options):
        try:
            validate_email(owner_email)
        except ValidationError:
            raise CommandError("--owner-email is not an e-mail address.") from None
        if slug:
            charity = Charity.objects.filter(slug=slug).first()
            if charity is None:
                raise CommandError(f"No organization with the slug {slug!r}.")
            if provisioning.has_owner(charity) and not add_owner:
                raise CommandError(f"{charity.name} already has an owner. Give --add-owner to add another one.")
            owner = provisioning.name_owner(charity, owner_email)
        else:
            if not name.strip():
                raise CommandError("--name is empty.")
            try:
                charity, owner = provisioning.create_organization(
                    name=name, owner_email=owner_email, default_locale=locale, default_currency=currency
                )
            except provisioning.PermissionsMissing:
                raise CommandError(
                    "No permissions yet: run seed_permissions first, the system roles need them."
                ) from None
            except provisioning.SecondOrganizationClosed:
                raise CommandError(
                    "This server already has an organization. Set MULTIPLE_ORGANIZATIONS=true to add another one, or use "
                    "--slug to name or invite the owner of the one that is here."
                ) from None
            except provisioning.UnknownCurrency:
                raise CommandError(
                    f"Unknown currency {currency!r}: give a code added by seed_currencies, e.g. USD or EUR."
                ) from None
            self.stdout.write(self.style.SUCCESS(f"Created {charity.name} ({charity.slug}, {charity.pk})."))
        if owner.membership is not None:
            self.stdout.write(f"{owner.membership.user.email} is the owner.")
            return
        self.stdout.write(f"Invited {owner.invitation.email} as the owner.")
        link = invitation_tokens.inviter_link(owner.invitation)
        if link:
            self.stdout.write("E-mail is not delivered here. Give them this link:")
            self.stdout.write(link)
