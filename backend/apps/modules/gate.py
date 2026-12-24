"""What an organization may use right now: whether it is blocked, and which modules are on.

The state is kept briefly in Django's cache, so most requests need no query. Refusing a request because of it is the web
layer's part (`api.modules.gate`).
"""

from dataclasses import dataclass

from asgiref.sync import sync_to_async
from django.core.cache import cache

from apps.modules.catalog import effective_modules
from apps.tenants.models import Charity

CACHE_TTL_SECONDS = 15


@dataclass(frozen=True)
class CharityAccess:
    exists: bool
    blocked: bool
    modules: frozenset[str]


_NOT_FOUND = CharityAccess(exists=False, blocked=False, modules=frozenset())


def _cache_key(charity_id) -> str:
    return f"modules-gate:{charity_id}"


def invalidate(charity_id) -> None:
    """Forget the cached state. Call it after a write that changes `is_active` or the module choices."""
    cache.delete(_cache_key(charity_id))


def _load(charity_id) -> CharityAccess:
    charity = Charity.objects.filter(id=charity_id).only("id", "is_active", "module_choices").first()
    if charity is None:
        return _NOT_FOUND
    return CharityAccess(exists=True, blocked=not charity.is_active, modules=frozenset(effective_modules(charity)))


def charity_access_sync(charity_id) -> CharityAccess:
    key = _cache_key(charity_id)
    cached = cache.get(key)
    if cached is not None:
        # Plain data in the cache, so a value survives a deploy that changes this class.
        return CharityAccess(exists=cached["exists"], blocked=cached["blocked"], modules=frozenset(cached["modules"]))
    access = _load(charity_id)
    cache.set(
        key,
        {"exists": access.exists, "blocked": access.blocked, "modules": sorted(access.modules)},
        timeout=CACHE_TTL_SECONDS,
    )
    return access


charity_access = sync_to_async(charity_access_sync)


def module_enabled_sync(charity_id, module: str) -> bool:
    access = charity_access_sync(charity_id)
    return not access.blocked and module in access.modules
