from django.contrib import admin

from apps.notifications.models import EmailOutbox, Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("event_type", "recipient", "title", "is_read", "created_at")
    list_filter = ("is_read", "event_type")
    search_fields = ("title", "recipient__email")
    readonly_fields = ("public_id", "created_at", "read_at")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "event_type", "email_enabled", "in_app_enabled")
    list_filter = ("event_type", "email_enabled", "in_app_enabled")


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
