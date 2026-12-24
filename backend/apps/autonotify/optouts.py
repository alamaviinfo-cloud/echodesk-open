"""Opt-outs from reminder e-mails, and the signed link that writes them.

The list is the organization's own and holds only a keyed hash of each address (changing `SECRET_KEY` makes the stored
hashes and the links already sent unusable). Transactional rules never read it.
"""

from django.core import signing
from django.utils.crypto import salted_hmac

from apps.autonotify.models import AutoNotifyOptOut
from apps.common.contacts import normalize_email
from apps.common.urls import build_api_url
from apps.mailer.services import frontend_link

SALT = "autonotify-opt-out"


def address_hash(address: str) -> str:
    return salted_hmac(SALT, normalize_email(address), algorithm="sha256").hexdigest()


def opted_out(charity, address: str) -> bool:
    return AutoNotifyOptOut.objects.filter(charity=charity, address_hash=address_hash(address)).exists()


def make_token(charity, address: str) -> str:
    """Names the organization and the address's hash, never the address. It does not expire: an old mail's link must
    still work."""
    return signing.Signer(salt=SALT).sign_object({"c": str(charity.pk), "h": address_hash(address)})


def read_token(token: str) -> tuple[str, str] | None:
    """(organization id, address hash) of a genuine link."""
    try:
        payload = signing.Signer(salt=SALT).unsign_object(token)
        return payload["c"], payload["h"]
    except signing.BadSignature, KeyError, TypeError, ValueError:
        return None


def opt_out(charity, digest: str) -> None:
    AutoNotifyOptOut.objects.get_or_create(charity=charity, address_hash=digest)


def unsubscribe_url(token: str) -> str:
    """The web app's page behind the link in the mail's footer; the page's button writes the opt-out."""
    return frontend_link(f"unsubscribe/{token}")


def list_headers(token: str) -> dict[str, str]:
    """The one-click unsubscribe headers (RFC 8058) of a reminder mail: the target opts out on a bare POST."""
    target = build_api_url(f"public/auto-notifications/unsubscribe/{token}")
    return {"List-Unsubscribe": f"<{target}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
