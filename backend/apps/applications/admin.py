from django.contrib import admin

from .models import ApplicationForm, ApplicationFormField, ApplicationSubmission


class FieldInline(admin.TabularInline):
    model = ApplicationFormField
    extra = 0


@admin.register(ApplicationForm)
class ApplicationFormAdmin(admin.ModelAdmin):
    list_display = ("title", "kind", "charity", "is_active", "created_at")
    list_filter = ("kind", "is_active")
    inlines = [FieldInline]


@admin.register(ApplicationSubmission)
class ApplicationSubmissionAdmin(admin.ModelAdmin):
    list_display = ("reference_code", "kind", "charity", "status", "created_at")
    list_filter = ("kind", "status")
    # Answers hold personal (and for beneficiaries sensitive) data: not shown in the admin.
    exclude = ("answers", "contact_phone_hash", "contact_email_hash", "ip_hash")
    readonly_fields = ("reference_code", "form", "volunteer", "beneficiary", "household", "files")
