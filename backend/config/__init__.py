import warnings
from pathlib import Path

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .ai import AISettings
from .auth import AuthSettings
from .cache import CacheSettings
from .database import DatabaseSettings
from .domain import DomainSettings
from .email import EmailBackend, EmailSettings
from .jobs import JobsSettings
from .log import LogSettings
from .sentry import SentrySettings
from .storage import StorageSettings

# Same bar as Django's `check --deploy` (security.W009).
MIN_SECRET_KEY_LENGTH = 50
MIN_SECRET_KEY_UNIQUE_CHARACTERS = 5


# For development only, and refused without DEBUG. Long enough for the libraries that sign with it, which would otherwise
# warn at every request.
DEVELOPMENT_SECRET_KEY = "django-insecure-development-key-that-everyone-knows"


def is_weak_secret_key(key: str) -> bool:
    return (
        len(key) < MIN_SECRET_KEY_LENGTH
        or len(set(key)) < MIN_SECRET_KEY_UNIQUE_CHARACTERS
        or key.startswith("django-insecure-")
    )


class Settings(BaseSettings):
    # Off unless switched on: a server set up without a .env refuses to start instead of running open.
    debug: bool = False
    secret_key: SecretStr = SecretStr(DEVELOPMENT_SECRET_KEY)
    version: str = "0.1.0"
    # The name shown in e-mails, exports and calendar files.
    brand_name: str = "EchoDesk Open"
    # One server, one organization. An umbrella organization that runs the server for several others switches this on;
    # until then nobody, the platform admin included, can add a second one (apps/tenants/provisioning.py).
    multiple_organizations: bool = False

    # Django's admin site (/admin) for superusers. Off: its sign-in has no two-factor step and no attempt limit.
    django_admin: bool = False

    # JWT. Access tokens are short (the web app keeps them in memory and refreshes through the cookie);
    # a refresh token lives this many days after its last use (each refresh rotates it).
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Media
    media_base_url: str = "http://localhost:8000"

    database: DatabaseSettings = DatabaseSettings()
    auth: AuthSettings = AuthSettings()
    domain: DomainSettings = DomainSettings()
    cache: CacheSettings = CacheSettings()
    ai: AISettings = AISettings()
    email: EmailSettings = EmailSettings()
    jobs: JobsSettings = JobsSettings()
    sentry: SentrySettings = SentrySettings()
    storage: StorageSettings = StorageSettings()
    log: LogSettings = LogSettings()

    model_config = SettingsConfigDict(
        env_file=Path(__file__).parent.parent / ".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        # A wrong or unknown line in .env (often a secret) is named in a validation error, never printed with its value.
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def _require_strong_secret_key_in_production(self):
        # SECRET_KEY signs JWTs, sessions, file download links and invite tokens: a guessable
        # one lets anyone forge them, so production refuses to start with the dev default.
        if not self.debug and is_weak_secret_key(self.secret_key.get_secret_value()):
            raise ValueError(
                f"SECRET_KEY must be at least {MIN_SECRET_KEY_LENGTH} random characters when DEBUG=false; "
                'generate one with: python -c "import secrets; print(secrets.token_urlsafe(50))"'
            )
        return self

    @model_validator(mode="after")
    def _warn_about_mails_in_the_log(self):
        if not self.debug and self.email.backend is EmailBackend.console:
            warnings.warn(
                "EMAIL__BACKEND=console: every e-mail, with its working invitation or password link, is written to the "
                "server log. Set EMAIL__BACKEND=smtp.",
                stacklevel=2,
            )
        return self


settings = Settings()
