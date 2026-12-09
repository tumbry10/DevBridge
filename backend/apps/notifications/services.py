"""In-app notifications, preferences, and EmailOutbox delivery services."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from apps.core.exceptions import ValidationDomainError
from apps.notifications.models import EmailOutbox, Notification, NotificationPreference

MAX_DELIVERY_ATTEMPTS = 3
RETRY_BACKOFF_MINUTES = (5, 15, 60)

# Security emails cannot be disabled in NotificationPreference (business-rules.md §8)
LOCKED_SECURITY_EVENTS = frozenset(
    {
        "EMAIL_VERIFICATION",
        "MAGIC_LINK",
        "PASSWORD_RESET",
        "CLIENT_INVITE",
    }
)


def enqueue_email(
    *,
    recipient_email: str,
    subject: str,
    body_text: str,
    event_type: str,
    body_html: str = "",
) -> EmailOutbox:
    """Queue a transactional email in the database outbox."""
    return EmailOutbox.objects.create(
        recipient_email=recipient_email.strip().lower(),
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        event_type=event_type,
        status=EmailOutbox.Status.QUEUED,
        next_attempt_at=timezone.now(),
    )


def dispatch_notification(
    *,
    recipient,
    event_type: str,
    title: str,
    message: str,
    deep_link: str = "",
    email_subject: str | None = None,
) -> tuple[Notification | None, EmailOutbox | None]:
    """Dispatch in-app notification and/or outbox email respecting user preferences."""
    if recipient is None or not getattr(recipient, "is_active", False):
        return None, None

    is_locked = event_type in LOCKED_SECURITY_EVENTS
    if is_locked:
        in_app_enabled = False
        email_enabled = True
    else:
        pref = NotificationPreference.objects.filter(
            user=recipient,
            event_type=event_type,
        ).first()
        in_app_enabled = pref.in_app_enabled if pref else True
        email_enabled = pref.email_enabled if pref else True

    notification = None
    outbox_row = None

    if in_app_enabled:
        notification = Notification.objects.create(
            recipient=recipient,
            event_type=event_type,
            title=title[:200],
            message=message,
            deep_link=deep_link[:255],
        )

    if email_enabled and recipient.email:
        outbox_row = enqueue_email(
            recipient_email=recipient.email,
            subject=email_subject or title,
            body_text=message,
            event_type=event_type,
        )

    return notification, outbox_row


def mark_notification_read(*, notification: Notification) -> Notification:
    """Mark a single notification as read."""
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    return notification


def mark_all_notifications_read(*, user) -> int:
    """Mark all unread notifications for a user as read."""
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True,
        read_at=timezone.now(),
    )


def update_notification_preference(
    *,
    user,
    event_type: str,
    email_enabled: bool,
    in_app_enabled: bool,
) -> NotificationPreference:
    """Create or update a user's preference, blocking disables on security events."""
    normalized_event = event_type.strip().upper()
    if normalized_event in LOCKED_SECURITY_EVENTS and not email_enabled:
        raise ValidationDomainError(
            "Security notifications cannot be disabled.",
            code="SECURITY_NOTIFICATION_LOCKED",
            fields={"event_type": [f"'{normalized_event}' is a locked security notification."]},
        )

    pref, _ = NotificationPreference.objects.update_or_create(
        user=user,
        event_type=normalized_event,
        defaults={
            "email_enabled": email_enabled,
            "in_app_enabled": in_app_enabled,
        },
    )
    return pref


def process_outbox_batch(*, limit: int = 50) -> dict[str, int]:
    """Deliver due queued emails with bounded exponential retry backoff."""
    now = timezone.now()
    due_rows = list(
        EmailOutbox.objects.filter(
            status=EmailOutbox.Status.QUEUED,
            next_attempt_at__lte=now,
        ).order_by("created_at")[:limit]
    )

    counts = {"sent": 0, "retried": 0, "failed": 0}
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@devbridge.local")

    for row in due_rows:
        row.attempts += 1
        try:
            message = EmailMultiAlternatives(
                subject=row.subject,
                body=row.body_text,
                from_email=from_email,
                to=[row.recipient_email],
            )
            if row.body_html:
                message.attach_alternative(row.body_html, "text/html")
            message.send(fail_silently=False)
        except Exception as exc:
            row.last_error = str(exc)
            if row.attempts >= MAX_DELIVERY_ATTEMPTS:
                row.status = EmailOutbox.Status.FAILED
                counts["failed"] += 1
            else:
                backoff_minutes = RETRY_BACKOFF_MINUTES[
                    min(row.attempts - 1, len(RETRY_BACKOFF_MINUTES) - 1)
                ]
                row.next_attempt_at = timezone.now() + timedelta(minutes=backoff_minutes)
                counts["retried"] += 1
            row.save(update_fields=["attempts", "last_error", "status", "next_attempt_at"])
        else:
            row.status = EmailOutbox.Status.SENT
            row.sent_at = timezone.now()
            row.last_error = ""
            row.save(update_fields=["attempts", "status", "sent_at", "last_error"])
            counts["sent"] += 1

    return counts
