from django.contrib import admin

from .models import Survey, SurveyCollector


class CollectorInline(admin.TabularInline):
    model = SurveyCollector
    extra = 0
    raw_id_fields = ("user", "assigned_by")


@admin.register(Survey)
class SurveyAdmin(admin.ModelAdmin):
    """Settings only: questions live in versions and answers hold personal (sometimes special-category) data, so
    neither versions nor responses nor their photos are shown in the admin."""

    list_display = ("__str__", "charity", "purpose", "status", "created_at")
    list_filter = ("purpose", "status")
    exclude = ("public_token",)
    raw_id_fields = ("charity", "created_by")
    inlines = [CollectorInline]
