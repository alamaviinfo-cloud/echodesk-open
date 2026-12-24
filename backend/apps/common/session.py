"""The sign-in behind the request in progress.

`api.dependencies.get_current_user` stores the access token's refresh family here. Code below the web layer reads it to
tell one sign-in of a person from another, for example to unlock child files on this device only.
"""

from contextvars import ContextVar

_current: ContextVar[str | None] = ContextVar("sign_in_family", default=None)


def current() -> str | None:
    """The refresh-token family of this request's sign-in; None outside a signed-in request."""
    return _current.get()


def set_current(family: str | None) -> None:
    _current.set(family)
