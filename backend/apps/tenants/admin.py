from django.contrib import admin

from apps.modules import gate

from .models import Charity, CharityProfile, Invitation, Membership


class MembershipInline(admin.TabularInline):
    model = Membership
    extra = 0
    readonly_fields = ("joined_at", "last_seen_at")


@admin.register(Charity)
class CharityAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    inlines = [MembershipInline]

    def has_add_permission(self, request):
        # An organization needs its system roles and an owner: `create_organization` makes all of it.
        return False

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        gate.invalidate(obj.pk)  # `is_active` or the modules may have changed


@admin.register(CharityProfile)
class CharityProfileAdmin(admin.ModelAdmin):
    list_display = ("charity", "city", "country", "updated_at")
    search_fields = ("charity__name",)


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "charity", "status", "is_owner", "joined_at", "last_seen_at")
    list_filter = ("status", "is_owner")
    search_fields = ("user__email", "charity__name")


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ("email", "charity", "status", "invited_by", "created_at", "expires_at")
    list_filter = ("status",)
    search_fields = ("email", "charity__name")
    # Sent only through the app: a row made here would have no link, and the hash is of no use to anyone.
    exclude = ("token_hash",)

    def has_add_permission(self, request):
        return False
