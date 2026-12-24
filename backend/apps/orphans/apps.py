from django.apps import AppConfig


class OrphansConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.orphans"
    verbose_name = "Child files"

    def ready(self):
        from . import signals  # noqa: F401
