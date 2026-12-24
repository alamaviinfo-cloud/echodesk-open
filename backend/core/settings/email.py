from email.utils import formataddr

from config import settings

_email = settings.email

EMAIL_BACKEND = _email.django_backend
EMAIL_HOST = _email.host
EMAIL_PORT = _email.port
EMAIL_HOST_USER = _email.username
# The plain value: a SecretStr would hand the SMTP server its mask "**********".
EMAIL_HOST_PASSWORD = _email.password.get_secret_value()
# Django refuses both at once; implicit TLS (465) wins when someone sets both.
EMAIL_USE_SSL = _email.use_ssl
EMAIL_USE_TLS = _email.use_tls and not _email.use_ssl
EMAIL_TIMEOUT = _email.timeout_seconds
DEFAULT_FROM_EMAIL = formataddr((_email.from_name or settings.brand_name, _email.from_address))
SERVER_EMAIL = DEFAULT_FROM_EMAIL
