from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.notifications.models import EmailOutbox
from apps.notifications.services import MAX_DELIVERY_ATTEMPTS, enqueue_email, process_outbox_batch


class EmailOutboxTests(TestCase):
    def test_enqueue_and_process_email_outbox_command(self):
        row = enqueue_email(
            recipient_email="client@example.com",
            subject="Welcome to DevBridge",
            body_text="Your request was received.",
            event_type="REQUEST_CONFIRMATION",
        )
        self.assertEqual(row.status, EmailOutbox.Status.QUEUED)

        out = StringIO()
        call_command("process_email_outbox", stdout=out)
        self.assertIn("sent=1", out.getvalue())

        row.refresh_from_db()
        self.assertEqual(row.status, EmailOutbox.Status.SENT)
        self.assertEqual(row.attempts, 1)
        self.assertIsNotNone(row.sent_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["client@example.com"])

    @patch(
        "apps.notifications.services.EmailMultiAlternatives.send",
        side_effect=RuntimeError("SMTP down"),
    )
    def test_failed_delivery_retries_then_marks_failed(self, _mock_send):
        row = enqueue_email(
            recipient_email="fail@example.com",
            subject="Test",
            body_text="Body",
            event_type="TEST_EVENT",
        )

        for attempt in range(1, MAX_DELIVERY_ATTEMPTS + 1):
            row.next_attempt_at = timezone.now()
            row.save(update_fields=["next_attempt_at"])
            counts = process_outbox_batch()
            row.refresh_from_db()
            if attempt < MAX_DELIVERY_ATTEMPTS:
                self.assertEqual(counts["retried"], 1)
                self.assertEqual(row.status, EmailOutbox.Status.QUEUED)
            else:
                self.assertEqual(counts["failed"], 1)
                self.assertEqual(row.status, EmailOutbox.Status.FAILED)
                self.assertIn("SMTP down", row.last_error)
