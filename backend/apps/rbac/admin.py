from django.contrib import admin

from .models import AuditLog, Permission, PermissionCategory, Role, RoleAssignment


class PermissionInline(admin.TabularInline):
    model = Permission
    extra = 0


@admin.register(PermissionCategory)
class PermissionCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "sort_order")
    inlines = [PermissionInline]


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ("codename", "name", "category")
    list_filter = ("category",)
    search_fields = ("codename", "name")


class RoleAssignmentInline(admin.TabularInline):
    model = RoleAssignment
    extra = 0
    readonly_fields = ("assigned_at",)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "charity", "is_system", "is_default", "hierarchy_level")
    list_filter = ("is_system", "is_default", "charity")
    search_fields = ("name", "charity__name")
    filter_horizontal = ("permissions",)
    inlines = [RoleAssignmentInline]


@admin.register(RoleAssignment)
class RoleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("membership", "role", "assigned_by", "assigned_at")
    list_filter = ("role__charity",)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "charity", "target_user", "target_role", "created_at")
    list_filter = ("action", "charity")
    search_fields = ("actor__email", "charity__name")
    readonly_fields = ("charity", "actor", "action", "target_user", "target_role", "details", "created_at")
