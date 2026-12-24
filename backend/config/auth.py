from pydantic_settings import BaseSettings

# Who may refresh in local development: the Nuxt dev server (its dev proxy forwards the browser's Origin).
DEV_APP_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")


class AuthSettings(BaseSettings):
    """Browser sessions (env prefix AUTH__): the refresh cookie and who may use it.

    The refresh token lives only in an HttpOnly cookie scoped to `/api/v1/auth`; the access token
    (`ACCESS_TOKEN_EXPIRE_MINUTES`) lives only in the web app's memory.
    """

    # Secure cookie, named `__Secure-rt`. Unset: on unless DEBUG — local http development gets a plain
    # `rt` cookie, because browsers drop `__Secure-` cookies that are not Secure.
    refresh_cookie_secure: bool | None = None
    # The web app's origin(s), comma-separated (e.g. https://app.example.org): a cookie refresh must come
    # from one of them. Empty: the origin of EMAIL__FRONTEND_URL. With DEBUG, the Nuxt dev server too.
    app_origins: str = ""
