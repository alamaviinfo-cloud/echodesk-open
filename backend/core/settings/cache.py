from urllib.parse import quote

from config import settings

cache_mapping = {
    "redis": {
        "default": {
            "BACKEND": "django_redis.cache.RedisCache",
            # Quoted: a generated password may hold URL characters (`/`, `@`, `#`); redis-py unquotes it.
            "LOCATION": f"redis://:{quote(settings.cache.redis_password, safe='')}@{settings.cache.redis_host}:6379/0",
            "OPTIONS": {
                "CLIENT_CLASS": "django_redis.client.DefaultClient",
            },
        }
    },
    "memory": {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "unique-snowflake",
        }
    },
    "dummy": {
        "default": {
            "BACKEND": "django.core.cache.backends.dummy.DummyCache",
        }
    },
}


CACHES = cache_mapping.get(settings.cache.cache_type.value)

if not settings.cache.cache_enabled:
    CACHES = cache_mapping.get("dummy")
