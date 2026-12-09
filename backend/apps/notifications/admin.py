from django.contrib import admin

from apps.notifications.models import EmailOutbox


@admin.register(EmailOutbox)
class EmailOutboxAdmin(admin.ModelAdmin):
    list_display = (
        "event_type",
        "recipient_email",
        "status",
        "attempts",
        "next_attempt_at",
        "sent_at",
        "created_at",
    )
    list_filter = ("status", "event_type")
    search_fields = ("recipient_email", "subject", "event_type")
    readonly_fields = (
        "recipient_email",
        "subject",
        "body_text",
        "body_html",
        "event_type",
        "status",
        "attempts",
        "last_error",
        "next_attempt_at",
        "sent_at",
        "created_at",
    )

