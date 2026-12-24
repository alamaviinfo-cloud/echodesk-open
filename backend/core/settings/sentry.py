"""Error reporting with Sentry, only when `SENTRY__DSN` is set.

It starts while Django loads its settings, so the API, the scheduler and every management command report alike. Nothing
personal leaves: no default PII (IPs, cookies, auth headers, e-mail), no request bodies and no local variables of stack
frames, because the records hold children's and families' data. Download links are blanked too.
"""

from config import settings
from config.sentry import SentrySettings
from core.log_formatting import redact_link_tokens

__all__: list[str] = []


def scrub(value):
    """`value` (an event, a breadcrumb, any part of them) with every download link blanked."""
    if isinstance(value, str):
        return redact_link_tokens(value)
    if isinstance(value, dict):
        return {key: scrub(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return type(value)(scrub(item) for item in value)
    return value


def init_sentry(sentry: SentrySettings, version: str) -> bool:
    if not sentry.enabled:
        return False
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration

    sentry_sdk.init(
        dsn=sentry.dsn.get_secret_value(),
        environment=sentry.environment,
        release=sentry.release or version,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        traces_sample_rate=sentry.traces_sample_rate,
        integrations=[DjangoIntegration(), StarletteIntegration(), FastApiIntegration()],
        before_send=lambda event, hint: scrub(event),
        before_send_transaction=lambda event, hint: scrub(event),
        before_breadcrumb=lambda crumb, hint: scrub(crumb),
    )
    return True


init_sentry(settings.sentry, settings.version)
