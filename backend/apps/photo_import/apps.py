from django.apps import AppConfig


class PhotoImportConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.photo_import"
    verbose_name = "Import from photos"

    def ready(self):
        from . import receivers

        receivers.connect()
