"""A small fixed-window rate limiter on Django's cache, for public (no-login) endpoints.

    limiter = RateLimit("apply-submit", limit=5, window_seconds=600)
    if not await limiter.ahit(client_ip(request), form_token):
        raise HTTPException(429, "error.rate_limited")

Counts live in the configured cache. The default cache is the memory of one process: with several worker processes set
up Redis (`CACHE__CACHE_TYPE=redis`), or each worker counts for itself and the limits are that much looser. Keys are hashed, so no IP address is ever
written to the cache in clear. With the dummy cache (caching disabled) nothing is
counted and nothing is limited.
"""

import hashlib
import ipaddress
import time
from dataclasses import dataclass
from functools import lru_cache

from asgiref.sync import sync_to_async
from django.core.cache import cache
from fastapi import HTTPException, Request, status

from config import settings

RATE_LIMITED = "error.rate_limited"

IPAddress = ipaddress.IPv4Address | ipaddress.IPv6Address
IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network


def client_ip(request: Request) -> str:
    """The caller's address. Only a trusted reverse proxy (`DOMAIN__TRUSTED_PROXIES`) is believed
    about X-Forwarded-For, and only its right-most entry — the one the proxy itself appended;
    entries left of it are client-supplied. A peer that is not a trusted proxy (someone reaching
    the app directly) is identified by its own address, whatever header it sends."""
    peer = request.client.host if request.client else ""
    if not _is_trusted_proxy(peer):
        return peer
    forwarded = request.headers.get("x-forwarded-for", "")
    hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
    if hops and _parse_ip(hops[-1]) is not None:
        return hops[-1]
    return peer


def _parse_ip(value: str) -> IPAddress | None:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return None
    # An IPv4 peer on a dual-stack socket shows up as ::ffff:a.b.c.d.
    return getattr(address, "ipv4_mapped", None) or address


def _is_trusted_proxy(peer: str) -> bool:
    address = _parse_ip(peer)
    return address is not None and any(
        address in network for network in _trusted_networks(settings.domain.trusted_proxies)
    )


@lru_cache(maxsize=4)
def _trusted_networks(spec: str) -> tuple[IPNetwork, ...]:
    return tuple(ipaddress.ip_network(entry.strip(), strict=False) for entry in spec.split(",") if entry.strip())


def _digest(parts: tuple[str, ...]) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:32]


@dataclass(frozen=True)
class RateLimit:
    scope: str
    limit: int
    window_seconds: int

    def _key(self, parts: tuple[str, ...]) -> str:
        window = int(time.time() // self.window_seconds)
        return f"rl:{self.scope}:{_digest(parts)}:{window}"

    def hit(self, *parts: str) -> bool:
        """Count one request for `parts`; False once the window's limit is exceeded."""
        key = self._key(parts)
        if cache.add(key, 1, timeout=self.window_seconds + 5):
            return True
        try:
            count = cache.incr(key)
        except ValueError:  # expired between add and incr
            cache.set(key, 1, timeout=self.window_seconds + 5)
            count = 1
        return count <= self.limit

    async def ahit(self, *parts: str) -> bool:
        return await sync_to_async(self.hit)(*parts)

    async def enforce(self, *parts: str) -> None:
        if not await self.ahit(*parts):
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=RATE_LIMITED)

    def reset(self, *parts: str) -> None:
        cache.delete(self._key(parts))
