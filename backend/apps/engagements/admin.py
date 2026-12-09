from django.contrib import admin

from apps.engagements.models import ServiceRequest


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "client", "budget_range", "status", "created_at")
    list_filter = ("status", "budget_range")
    search_fields = ("reference", "title", "client__email")
    readonly_fields = ("public_id", "reference", "created_at", "updated_at")

