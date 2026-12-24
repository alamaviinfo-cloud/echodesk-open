from django.contrib import admin

from apps.history.models import ChangeLog


@admin.register(ChangeLog)
class ChangeLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "charity", "actor", "source", "action", "model_label", "object_repr")
    list_filter = ("source", "action", "module")
    search_fields = ("object_repr", "root_repr", "object_id")
    readonly_fields = [f.name for f in ChangeLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
