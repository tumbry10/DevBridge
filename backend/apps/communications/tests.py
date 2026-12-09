from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.engagements.models import ServiceRequest
from apps.engagements.services import create_service_request, transition_request


class CommunicationsTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng-comm@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_a = register_client(
            email="comm-a@example.com",
            full_name="Client A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="comm-b@example.com",
            full_name="Client B",
            password="StrongPassword!123",
        )
        self.req_a = create_service_request(
            client=self.client_a,
            title="Messaging Test Request",
            description="Discuss requirements.",
        )

    def test_conversation_messaging_idor_and_awaiting_client_reply_transition(self):
        # Move request SUBMITTED -> IN_REVIEW -> AWAITING_CLIENT
        transition_request(
            service_request=self.req_a,
            target_status=ServiceRequest.Status.IN_REVIEW,
            actor=self.engineer,
        )
        transition_request(
            service_request=self.req_a,
            target_status=ServiceRequest.Status.AWAITING_CLIENT,
            actor=self.engineer,
            note="Please share sample CSV.",
        )

        api_a = APIClient()
        api_a.force_authenticate(user=self.client_a)
        api_b = APIClient()
        api_b.force_authenticate(user=self.client_b)

        # Client A opens engagement conversation
        conv_res = api_a.post(
            "/api/v1/conversations/",
            {"request_public_id": str(self.req_a.public_id)},
            format="json",
        )
        self.assertEqual(conv_res.status_code, 200)
        conv_id = conv_res.json()["public_id"]

        # Client B cannot read or post into Client A's conversation
        self.assertEqual(api_b.get(f"/api/v1/conversations/{conv_id}/messages/").status_code, 404)
        self.assertEqual(
            api_b.post(
                f"/api/v1/conversations/{conv_id}/messages/",
                {"body": "Intruder"},
                format="json",
            ).status_code,
            404,
        )

        # Client A replies -> auto-transitions request AWAITING_CLIENT -> IN_REVIEW
        msg_res = api_a.post(
            f"/api/v1/conversations/{conv_id}/messages/",
            {"body": "Here are the clarified requirements."},
            format="json",
        )
        self.assertEqual(msg_res.status_code, 201)
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.IN_REVIEW)

