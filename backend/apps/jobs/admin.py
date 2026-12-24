from django.contrib import admin

from .models import ScheduledJobState


@admin.register(ScheduledJobState)
class ScheduledJobStateAdmin(admin.ModelAdmin):
    list_display = ("name", "last_status", "last_started_at", "last_duration_ms", "consecutive_failures")
    list_filter = ("last_status",)
    readonly_fields = [field.name for field in ScheduledJobState._meta.fields]

    def has_add_permission(self, request):
        return False
