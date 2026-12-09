from django.contrib import admin

from apps.engagements.models import Enquiry, RequestStatusHistory, ServiceRequest


class RequestStatusHistoryInline(admin.TabularInline):
    model = RequestStatusHistory
    extra = 0
    readonly_fields = ("previous_status", "new_status", "changed_by", "note", "created_at")

    def has_add_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "client", "budget_range", "status", "created_at")
    list_filter = ("status", "budget_range")
    search_fields = ("reference", "title", "client__email")
    readonly_fields = ("public_id", "reference", "created_at", "updated_at")
    inlines = [RequestStatusHistoryInline]


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = ("reference", "subject", "name", "email", "status", "utm_source", "created_at")
    list_filter = ("status", "utm_source")
    search_fields = ("reference", "subject", "name", "email")
    readonly_fields = ("public_id", "reference", "consent_given_at", "created_at")
