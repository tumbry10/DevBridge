from io import StringIO
from unittest.mock import patch

from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.services import register_client
from apps.notifications.models import EmailOutbox, Notification
from apps.notifications.services import (
    MAX_DELIVERY_ATTEMPTS,
    dispatch_notification,
    enqueue_email,
    process_outbox_batch,
)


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


class InAppNotificationAndPreferenceTests(TestCase):
    def setUp(self):
        self.client_a = register_client(
            email="notif-a@example.com",
            full_name="Notif A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="notif-b@example.com",
            full_name="Notif B",
            password="StrongPassword!123",
        )

    def test_preferences_and_locked_security_events_and_idor(self):
        api_a = APIClient()
        api_a.force_authenticate(user=self.client_a)

        # Cannot disable locked security event
        locked_res = api_a.patch(
            "/api/v1/profile/notifications/",
            {"event_type": "MAGIC_LINK", "email_enabled": False, "in_app_enabled": False},
            format="json",
        )
        self.assertEqual(locked_res.status_code, 400)
        self.assertEqual(locked_res.json()["error"]["code"], "SECURITY_NOTIFICATION_LOCKED")

        # Can disable email for an optional event while keeping in-app enabled
        pref_res = api_a.patch(
            "/api/v1/profile/notifications/",
            {"event_type": "PROPOSAL_SENT", "email_enabled": False, "in_app_enabled": True},
            format="json",
        )
        self.assertEqual(pref_res.status_code, 200)

        notif, outbox = dispatch_notification(
            recipient=self.client_a,
            event_type="PROPOSAL_SENT",
            title="Proposal ready",
            message="Please review proposal.",
            deep_link="/portal/proposals",
        )
        self.assertIsNotNone(notif)
        self.assertIsNone(outbox)

        # Client B cannot see or mark Client A's notification read
        api_b = APIClient()
        api_b.force_authenticate(user=self.client_b)
        self.assertEqual(api_b.get("/api/v1/notifications/").json()["count"], 0)
        self.assertEqual(
            api_b.post(f"/api/v1/notifications/{notif.public_id}/read/").status_code,
            404,
        )

        # Client A marks it read
        read_res = api_a.post(f"/api/v1/notifications/{notif.public_id}/read/")
        self.assertEqual(read_res.status_code, 200)
        self.assertTrue(read_res.json()["is_read"])

        # Mark all read
        dispatch_notification(
            recipient=self.client_a,
            event_type="PROJECT_CREATED",
            title="Project created",
            message="Project ready.",
        )
        all_res = api_a.post("/api/v1/notifications/read-all/")
        self.assertEqual(all_res.status_code, 200)
        self.assertEqual(all_res.json()["marked_read"], 1)
        self.assertEqual(
            Notification.objects.filter(recipient=self.client_a, is_read=False).count(), 0
        )
