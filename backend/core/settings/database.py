from config import settings

from .base import BASE_DIR

db_mapping = {
    "sqlite": {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    },
    "postgres": {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": settings.database.name,
            "USER": settings.database.user,
            "PASSWORD": settings.database.password,
            "HOST": settings.database.host,
            "PORT": settings.database.port,
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {
                # One pool per process, sized per service (DATABASE__POOL_*).
                "pool": {
                    "min_size": min(settings.database.pool_min_size, settings.database.pool_max_size),
                    "max_size": settings.database.pool_max_size,
                    "timeout": settings.database.pool_timeout,
                },
            },
        }
    },
}


DATABASES = db_mapping.get(settings.database.type.value)
