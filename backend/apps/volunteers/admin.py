from django.contrib import admin

from .models import (
    Volunteer,
    VolunteerAvailabilitySlot,
    VolunteerCertification,
    VolunteerDocument,
    VolunteerLanguage,
    VolunteerReference,
    VolunteerSkill,
    VolunteerStatusLog,
)


class VolunteerSkillInline(admin.TabularInline):
    model = VolunteerSkill
    extra = 0


class VolunteerLanguageInline(admin.TabularInline):
    model = VolunteerLanguage
    extra = 0


class VolunteerCertificationInline(admin.TabularInline):
    model = VolunteerCertification
    extra = 0


class VolunteerAvailabilitySlotInline(admin.TabularInline):
    model = VolunteerAvailabilitySlot
    extra = 0


class VolunteerReferenceInline(admin.TabularInline):
    model = VolunteerReference
    extra = 0


class VolunteerDocumentInline(admin.TabularInline):
    model = VolunteerDocument
    extra = 0


class VolunteerStatusLogInline(admin.TabularInline):
    model = VolunteerStatusLog
    extra = 0
    readonly_fields = ("from_status", "to_status", "changed_by", "changed_at", "note")
    can_delete = False


@admin.register(Volunteer)
class VolunteerAdmin(admin.ModelAdmin):
    list_display = ("code", "full_name", "email", "charity", "status", "created_at")
    list_filter = ("status", "charity", "is_deleted", "availability_frequency")
    search_fields = ("first_name", "last_name", "email", "code")
    readonly_fields = ("created_at", "updated_at", "applied_at")
    inlines = [
        VolunteerSkillInline,
        VolunteerLanguageInline,
        VolunteerCertificationInline,
        VolunteerAvailabilitySlotInline,
        VolunteerReferenceInline,
        VolunteerDocumentInline,
        VolunteerStatusLogInline,
    ]
