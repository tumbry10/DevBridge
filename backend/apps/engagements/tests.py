from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.engagements.models import ServiceRequest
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

        # Client B cannot list or retrieve Client A's request
        api_b = APIClient()
        api_b.force_authenticate(user=self.client_b)
        list_b = api_b.get("/api/v1/requests/")
        self.assertEqual(list_b.status_code, 200)
        self.assertEqual(list_b.json()["count"], 0)

        detail_b = api_b.get(f"/api/v1/requests/{data['public_id']}/")
        self.assertEqual(detail_b.status_code, 404)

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

