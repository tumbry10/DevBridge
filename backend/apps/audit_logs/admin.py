from django.contrib import admin

from apps.audit_logs.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("action", "object_type", "object_id", "actor", "ip_address", "created_at")
    list_filter = ("object_type", "action")
    search_fields = ("action", "object_id", "description", "actor__email")
    readonly_fields = (
        "actor",
        "action",
        "object_type",
        "object_id",
        "description",
        "metadata",
        "ip_address",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
