"""Transactional EmailOutbox queuing and delivery services."""

from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

from apps.notifications.models import EmailOutbox

MAX_DELIVERY_ATTEMPTS = 3
RETRY_BACKOFF_MINUTES = (5, 15, 60)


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
