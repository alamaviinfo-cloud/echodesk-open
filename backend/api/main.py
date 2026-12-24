"""The application: FastAPI under `/api/v1`, Django (the admin site) for everything else."""

import logging
import os
import warnings

import django
from jwt.warnings import InsecureKeyLengthWarning

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from core.log_formatting import install_access_redaction  # noqa: E402

install_access_redaction()  # download links never reach the access log

from django.core.asgi import get_asgi_application  # noqa: E402
from fastapi import Depends, FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from starlette.websockets import WebSocketClose  # noqa: E402

from api.applications import router as applications_router  # noqa: E402
from api.asgi_context import RequestThreadContext  # noqa: E402
from api.assessments import router as assessments_router  # noqa: E402
from api.auth.routes import router as auth_router  # noqa: E402
from api.auth.twofactor import router as two_factor_router  # noqa: E402
from api.autonotify import router as autonotify_router  # noqa: E402
from api.beneficiaries import router as beneficiaries_router  # noqa: E402
from api.currencies import router as currencies_router  # noqa: E402
from api.files import router as files_router  # noqa: E402
from api.health import router as health_router  # noqa: E402
from api.history import router as history_router  # noqa: E402
from api.history.middleware import ChangeContextMiddleware  # noqa: E402
from api.jobs import router as jobs_router  # noqa: E402
from api.modules.gate import platform_gate  # noqa: E402
from api.notify.preferences_routes import router as notification_preferences_router  # noqa: E402
from api.orphans import router as orphans_router  # noqa: E402
from api.photo_import import router as photo_import_router  # noqa: E402
from api.rbac import router as rbac_router  # noqa: E402
from api.rbac.suggested_role_routes import router as rbac_suggested_roles_router  # noqa: E402
from api.request_id import RequestIdMiddleware  # noqa: E402
from api.security_headers import SecurityHeadersMiddleware  # noqa: E402
from api.surveys import router as surveys_router  # noqa: E402
from api.tasks import router as tasks_router  # noqa: E402
from api.teams import router as teams_router  # noqa: E402
from api.tenants import router as tenants_router  # noqa: E402
from api.uploads.routes import public_router as private_files_public_router  # noqa: E402
from api.volunteers import router as volunteers_router  # noqa: E402
from config import is_weak_secret_key, settings  # noqa: E402

if is_weak_secret_key(settings.secret_key.get_secret_value()):  # only possible with DEBUG=true
    # Said once, here: the signing library would repeat it at every token.
    warnings.filterwarnings("ignore", category=InsecureKeyLengthWarning)
    logging.getLogger(__name__).warning(
        "The signing key is the public development key or too short. Set SECRET_KEY before this server holds real data."
    )

fastapi_app = FastAPI(
    title="EchoDesk Open API",
    debug=settings.debug,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
    version=settings.version,
    # Blocked organizations and modules that are off are refused here, before any route runs.
    dependencies=[Depends(platform_gate)],
)

# Who is changing data in this request (change history); set before any route runs.
fastapi_app.add_middleware(ChangeContextMiddleware)
fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if settings.debug else settings.domain.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # The web app names downloads from the server's suggestion and warns when an export was cut.
    expose_headers=["Content-Disposition", "ETag", "Retry-After", "X-Export-Truncated"],
)
# Every log line of the request carries its id, and the response returns it (X-Request-ID).
fastapi_app.add_middleware(RequestIdMiddleware)
fastapi_app.add_middleware(SecurityHeadersMiddleware)

ROUTERS = (
    health_router,
    auth_router,
    two_factor_router,
    tenants_router,
    rbac_router,
    rbac_suggested_roles_router,
    currencies_router,
    teams_router,
    tasks_router,
    files_router,
    private_files_public_router,
    history_router,
    notification_preferences_router,
    autonotify_router,
    jobs_router,
    beneficiaries_router,
    assessments_router,
    # Before the child files: `/orphans/photo-import` must not be read as the id of a file.
    photo_import_router,
    orphans_router,
    surveys_router,
    applications_router,
    volunteers_router,
)
for router in ROUTERS:
    fastapi_app.include_router(router)

API_PREFIX = "/api/v1"
django_asgi = get_asgi_application()
# Django's own handler gives each request its own sync thread and closes its database connections. `/api/v1` bypasses
# that handler, so this wrapper does the same.
api_app = RequestThreadContext(fastapi_app)


async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        await fastapi_app(scope, receive, send)
    elif scope["type"] == "websocket":
        # There is no WebSocket endpoint, and Django cannot take one: refuse the handshake.
        await WebSocketClose()(scope, receive, send)
    elif scope["path"] == API_PREFIX or scope["path"].startswith(f"{API_PREFIX}/"):
        await api_app({**scope, "path": scope["path"][len(API_PREFIX) :], "root_path": API_PREFIX}, receive, send)
    else:
        await django_asgi(scope, receive, send)
