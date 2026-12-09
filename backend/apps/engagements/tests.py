from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.audit_logs.models import AuditLog
from apps.engagements.models import RequestStatusHistory, ServiceRequest
from apps.engagements.services import create_service_request
from apps.notifications.models import EmailOutbox


class ServiceRequestApiTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_a = register_client(
            email="a@example.com",
            full_name="Client A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="b@example.com",
            full_name="Client B",
            password="StrongPassword!123",
        )

    def test_client_creates_request_and_cross_client_idor_is_blocked(self):
        api_a = APIClient()
        api_a.force_authenticate(user=self.client_a)

        res = api_a.post(
            "/api/v1/requests/",
            {
                "title": "Client Portal MVP",
                "description": "Need a custom portal for managing customer orders.",
                "budget_range": ServiceRequest.BudgetRange.RANGE_5K_15K,
                "timeline": "6 weeks",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["reference"].startswith("REQ-"))
        self.assertEqual(data["status"], "SUBMITTED")
        self.assertEqual(data["client_status_label"], "Received")
        self.assertEqual(EmailOutbox.objects.count(), 2)
        self.assertEqual(RequestStatusHistory.objects.count(), 1)
        self.assertEqual(AuditLog.objects.filter(action="REQUEST_CREATED").count(), 1)

        # Client B cannot list, retrieve, or transition Client A's request
        api_b = APIClient()
        api_b.force_authenticate(user=self.client_b)
        list_b = api_b.get("/api/v1/requests/")
        self.assertEqual(list_b.status_code, 200)
        self.assertEqual(list_b.json()["count"], 0)

        detail_b = api_b.get(f"/api/v1/requests/{data['public_id']}/")
        self.assertEqual(detail_b.status_code, 404)

        trans_b = api_b.post(
            f"/api/v1/requests/{data['public_id']}/transition/",
            {"target_status": "CANCELLED"},
            format="json",
        )
        self.assertEqual(trans_b.status_code, 404)

        # Engineer can see all requests
        api_eng = APIClient()
        api_eng.force_authenticate(user=self.engineer)
        list_eng = api_eng.get("/api/v1/requests/")
        self.assertEqual(list_eng.status_code, 200)
        self.assertEqual(list_eng.json()["count"], 1)

        # Engineer cannot POST a client service request
        eng_post = api_eng.post(
            "/api/v1/requests/",
            {"title": "Nope", "description": "Nope"},
            format="json",
        )
        self.assertEqual(eng_post.status_code, 403)

    def test_state_machine_transitions_audit_and_illegal_409(self):
        req = create_service_request(
            client=self.client_a,
            title="Workflow Engine",
            description="Custom state workflow.",
        )
        api_a = APIClient()
        api_a.force_authenticate(user=self.client_a)
        api_eng = APIClient()
        api_eng.force_authenticate(user=self.engineer)

        # Client cannot move SUBMITTED -> IN_REVIEW (engineer only)
        forbidden = api_a.post(
            f"/api/v1/requests/{req.public_id}/transition/",
            {"target_status": "IN_REVIEW"},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 403)

        # Engineer moves SUBMITTED -> IN_REVIEW -> AWAITING_CLIENT
        r1 = api_eng.post(
            f"/api/v1/requests/{req.public_id}/transition/",
            {"target_status": "IN_REVIEW", "note": "Starting review"},
            format="json",
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.json()["status"], "IN_REVIEW")

        r2 = api_eng.post(
            f"/api/v1/requests/{req.public_id}/transition/",
            {"target_status": "AWAITING_CLIENT", "note": "Need sample CSV"},
            format="json",
        )
        self.assertEqual(r2.status_code, 200)

        # Illegal transition: AWAITING_CLIENT -> WON returns 409
        illegal = api_eng.post(
            f"/api/v1/requests/{req.public_id}/transition/",
            {"target_status": "WON"},
            format="json",
        )
        self.assertEqual(illegal.status_code, 409)
        self.assertEqual(illegal.json()["error"]["code"], "INVALID_STATE_TRANSITION")

        # Client replies AWAITING_CLIENT -> IN_REVIEW
        r3 = api_a.post(
            f"/api/v1/requests/{req.public_id}/transition/",
            {"target_status": "IN_REVIEW", "note": "Uploaded CSV"},
            format="json",
        )
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(len(r3.json()["status_history"]), 4)
        self.assertEqual(AuditLog.objects.filter(action="REQUEST_STATUS_CHANGED").count(), 3)

    def test_purge_unverified_requests_command(self):
        old_req = ServiceRequest.objects.create(
            reference="REQ-2026-9001",
            guest_email="old@example.com",
            title="Old Guest",
            description="Stale",
            status=ServiceRequest.Status.UNVERIFIED,
        )
        ServiceRequest.objects.filter(pk=old_req.pk).update(
            created_at=timezone.now() - timedelta(days=8)
        )
        fresh_req = ServiceRequest.objects.create(
            reference="REQ-2026-9002",
            guest_email="fresh@example.com",
            title="Fresh Guest",
            description="Recent",
            status=ServiceRequest.Status.UNVERIFIED,
        )

        out = StringIO()
        call_command("purge_unverified_requests", stdout=out)
        self.assertIn("Purged 1", out.getvalue())
        self.assertFalse(ServiceRequest.objects.filter(pk=old_req.pk).exists())
        self.assertTrue(ServiceRequest.objects.filter(pk=fresh_req.pk).exists())
        self.assertEqual(AuditLog.objects.filter(action="UNVERIFIED_REQUESTS_PURGED").count(), 1)
