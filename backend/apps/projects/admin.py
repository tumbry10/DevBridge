from django.contrib import admin

from apps.projects.models import Project, ProjectMilestone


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

