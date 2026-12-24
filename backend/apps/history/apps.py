from django.apps import AppConfig


class HistoryConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.history"
    verbose_name = "Change history (who changed what, with undo)"

    def ready(self):
        from apps.history import recorder

        recorder.connect()
