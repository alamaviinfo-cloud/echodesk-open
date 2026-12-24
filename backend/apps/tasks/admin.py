from django.contrib import admin

from .models import Task, TaskBoard, TaskLabel, TaskSection


class TaskSectionInline(admin.TabularInline):
    model = TaskSection
    extra = 0
    fields = ("name", "sort_order")


@admin.register(TaskBoard)
class TaskBoardAdmin(admin.ModelAdmin):
    list_display = ("name", "charity", "is_archived", "created_at")
    list_filter = ("is_archived",)
    search_fields = ("name",)
    inlines = [TaskSectionInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "board", "section", "due_date", "priority", "is_completed")
    list_filter = ("is_completed", "priority")
    search_fields = ("title",)


@admin.register(TaskLabel)
class TaskLabelAdmin(admin.ModelAdmin):
    list_display = ("name", "color", "charity")


# TaskComment is what people write to each other: never in the admin.
