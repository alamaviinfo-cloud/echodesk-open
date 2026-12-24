"""`GET /charities/{id}/bootstrap`: the app's startup context for one organization in one request.

Each part is built by the same code as its own endpoint, which stays for other callers.
"""

from apps.modules.catalog import effective_modules

from .schemas import CharityOut


def bootstrap_sync(charity, user) -> dict:
    # Imported here: the tenants router loads early, before the routers these modules pull in.
    from api.rbac.my_permissions import my_permissions_sync
    from api.tasks.services import unread_notification_count_sync

    return {
        "charity": CharityOut.from_charity(charity),
        "permissions": my_permissions_sync(charity, user),
        "modules": effective_modules(charity),
        "unread_notifications": unread_notification_count_sync(charity, user),
    }
