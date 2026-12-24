"""Helpers for the sign-in tests: requests as the web app makes them, and links read out of an e-mail."""

import re
from urllib.parse import unquote

from api.auth import sessions

AUTH = "/api/v1/auth"
PASSWORD = "testpass123"
# What the web app's own page sends along with the refresh cookie.
FROM_THE_APP = {"Origin": "http://localhost:3000", "X-Requested-With": "echodesk"}


async def sign_in(client, user, password=PASSWORD):
    return await client.post(f"{AUTH}/token", data={"username": user.email, "password": password})


def bearer(answer) -> dict:
    return {"Authorization": f"Bearer {answer.json()['access_token']}"}


def cookie_of(answer) -> str:
    return answer.cookies[sessions.cookie_name()]


async def refresh(client, cookie, headers=FROM_THE_APP):
    client.cookies.clear()
    return await client.post(
        f"{AUTH}/token/refresh", headers={**headers, "Cookie": f"{sessions.cookie_name()}={cookie}"}
    )


def link_token(mail, path: str) -> str:
    """The token of the link to `path` in an e-mail: `/path?token=…` or `/path/…`."""
    return unquote(re.search(rf"{path}(?:\?token=|/)([^\s\"&<]+)", mail.body).group(1))
