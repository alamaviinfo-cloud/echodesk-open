from pydantic import SecretStr
from pydantic_settings import BaseSettings


class SentrySettings(BaseSettings):
    """Error reporting (env prefix SENTRY__). Off while `dsn` is empty.

    Initialised in `core/settings/sentry.py` for every process that loads Django
    (API, worker, scheduler, management commands). Personal data is never sent:
    no default PII, no request bodies, no local variables.
    """

    dsn: SecretStr = SecretStr("")
    environment: str = "development"
    # Empty: the app version (`VERSION`), so every deploy is told apart by its version.
    release: str = ""
    # Share of requests traced for performance monitoring (0 = errors only).
    traces_sample_rate: float = 0.0

    @property
    def enabled(self) -> bool:
        return bool(self.dsn.get_secret_value())
