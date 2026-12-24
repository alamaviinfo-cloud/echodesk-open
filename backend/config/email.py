from enum import Enum

from pydantic import SecretStr
from pydantic_settings import BaseSettings


class EmailBackend(Enum):
    console = "console"  # prints mails to the server log (development default)
    smtp = "smtp"
    locmem = "locmem"  # keeps mails in django.core.mail.outbox (tests)
    dummy = "dummy"  # drops every mail


DJANGO_EMAIL_BACKENDS = {
    EmailBackend.console: "django.core.mail.backends.console.EmailBackend",
    EmailBackend.smtp: "django.core.mail.backends.smtp.EmailBackend",
    EmailBackend.locmem: "django.core.mail.backends.locmem.EmailBackend",
    EmailBackend.dummy: "django.core.mail.backends.dummy.EmailBackend",
}


class EmailSettings(BaseSettings):
    """Outgoing e-mail (env prefix EMAIL__): invitations, password reset, verification, notifications.

    Mails are rendered and stored by `apps.mailer` and delivered after commit on a background
    thread; `send_pending_emails` retries the ones that failed.
    """

    backend: EmailBackend = EmailBackend.console
    host: str = "localhost"
    port: int = 587
    username: str = ""
    password: SecretStr = SecretStr("")
    use_tls: bool = True
    use_ssl: bool = False
    timeout_seconds: int = 15
    from_address: str = "noreply@example.org"
    from_name: str = ""  # empty → the brand name
    # The web app's public address: every link in an e-mail starts with it.
    frontend_url: str = "http://localhost:3000"
    # Background threads that talk to the mail server.
    workers: int = 2

    @property
    def django_backend(self) -> str:
        return DJANGO_EMAIL_BACKENDS[self.backend]

    @property
    def frontend_base(self) -> str:
        return self.frontend_url.rstrip("/")
