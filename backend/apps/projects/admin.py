from django.contrib import admin

from apps.projects.models import (
    ChangeRequest,
    MilestoneApproval,
    Project,
    ProjectActivity,
    ProjectMilestone,
    ProjectUpdate,
    Task,
)


class ProjectMilestoneInline(admin.TabularInline):
    model = ProjectMilestone
    extra = 0
    readonly_fields = ("public_id",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "client", "status", "start_date", "due_date")
    list_filter = ("status",)
    search_fields = ("reference", "title", "client__email")
    readonly_fields = ("public_id", "reference", "created_at", "updated_at")
    inlines = [ProjectMilestoneInline]


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "status", "priority", "visibility", "due_date")
    list_filter = ("status", "priority", "visibility")


@admin.register(ChangeRequest)
class ChangeRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "project", "title", "amount_delta", "days_delta", "status")
    list_filter = ("status",)


@admin.register(ProjectUpdate)
class ProjectUpdateAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "visibility", "author", "created_at")
    list_filter = ("visibility",)


@admin.register(MilestoneApproval)
class MilestoneApprovalAdmin(admin.ModelAdmin):
    list_display = ("milestone", "actor", "decision", "is_engineer_override", "created_at")
    readonly_fields = (
        "milestone",
        "actor",
        "decision",
        "is_engineer_override",
        "comment",
        "created_at",
    )


@admin.register(ProjectActivity)
class ProjectActivityAdmin(admin.ModelAdmin):
    list_display = ("project", "activity_type", "visibility", "actor", "created_at")
    readonly_fields = (
        "project",
        "actor",
        "activity_type",
        "description",
        "visibility",
        "created_at",
    )
