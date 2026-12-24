"""The secret of an invitation link (staff and owner invitations).

The link is `/invite/<token>`: 256 random bits, made when the invitation is (re)sent, kept only as its SHA-256
(`Invitation.token_hash`) and carried only by the e-mail. Sending again makes a new token, so an earlier link stops
working. The invitation's id is a plain identifier (listed to admins, shown in API answers) and opens nothing.

When the deployment cannot deliver e-mail (the console/locmem/dummy backends: development, a trial without SMTP),
the one who sent the invitation gets its link once in the answer (`inviter_link`), never again in a list. The owner
or an Admin may also ask for a new link to copy by hand (`fresh_link`), whatever the mail backend.
"""

import hashlib
import secrets

from django.conf import settings

TOKEN_BYTES = 32
_MAX_TOKEN_LENGTH = 128
_UNDELIVERABLE_BACKENDS = ("console", "locmem", "dummy")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(invitation, *, hand_to_sender: bool = False) -> str:
    """A fresh token for `invitation` (the previous link stops working); the plain token is kept on the instance
    (`plain_token`) for the e-mail being built, never stored.

    `hand_to_sender`: the caller may show the sender this link (`inviter_link`); it is handed over only while e-mail
    cannot be delivered. `link_handed_out` records whether it was, in the same
    save: a link someone else held does not prove the invited mailbox (`register_from_invitation`)."""
    token = secrets.token_urlsafe(TOKEN_BYTES)
    invitation.token_hash = hash_token(token)
    invitation.link_handed_out = hand_to_sender and not email_delivers()
    invitation.save(update_fields=["token_hash", "link_handed_out"])
    invitation.plain_token = token
    return token


def lookup(token: str) -> dict | None:
    """Filter kwargs for the invitation a link's token names, or None for a token that cannot be one."""
    token = (token or "").strip()
    if not token or len(token) > _MAX_TOKEN_LENGTH:
        return None
    return {"token_hash": hash_token(token)}


def email_delivers() -> bool:
    backend = getattr(settings, "EMAIL_BACKEND", "")
    return not any(f".{name}." in backend for name in _UNDELIVERABLE_BACKENDS)


def inviter_link(invitation) -> str | None:
    """The link to hand over by hand, only right after (re)sending with `issue(..., hand_to_sender=True)` and only
    while e-mail cannot be delivered."""
    token = getattr(invitation, "plain_token", "")
    if not token or not invitation.link_handed_out:
        return None
    from apps.mailer.services import frontend_link

    return frontend_link(f"/invite/{token}")


def fresh_link(invitation) -> str:
    """A new link for `invitation`, to copy and hand over by hand (no e-mail): the new token replaces the stored hash, so
    the previous link stops working. The caller has already checked who may ask (owner or Admin);
    the plain link is returned this once and never stored or listed. It is marked handed out, so an
    account made through it starts unverified."""
    from apps.mailer.services import frontend_link

    token = secrets.token_urlsafe(TOKEN_BYTES)
    invitation.token_hash = hash_token(token)
    invitation.link_handed_out = True
    invitation.save(update_fields=["token_hash", "link_handed_out"])
    return frontend_link(f"/invite/{token}")
