from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.audit_logs.models import AuditLog
from apps.engagements.models import ServiceRequest
from apps.engagements.services import create_service_request
from apps.projects.models import MilestoneApproval, Project, ProjectActivity, Visibility
from apps.proposals.services import accept_proposal, create_proposal, send_proposal


class ProjectHardeningTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng-proj@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_a = register_client(
            email="proj-a@example.com",
            full_name="Client A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="proj-b@example.com",
            full_name="Client B",
            password="StrongPassword!123",
        )
        self.req = create_service_request(
            client=self.client_a,
            title="Delivery Project",
            description="End-to-end delivery test.",
        )
        prop = create_proposal(
            engineer=self.engineer,
            service_request=self.req,
            title="Delivery Proposal",
            scope="Full delivery",
            total_amount=Decimal("3000.00"),
            estimated_days=20,
            valid_until=timezone.localdate() + timedelta(days=7),
            milestones=[{"title": "Milestone 1", "amount": Decimal("3000.00")}],
        )
        send_proposal(engineer=self.engineer, proposal=prop)
        _, self.project, _ = accept_proposal(client=self.client_a, proposal=prop)
        self.milestone = self.project.milestones.first()

    def test_milestones_delivery_override_and_request_auto_close(self):
        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)
        client_api = APIClient()
        client_api.force_authenticate(user=self.client_a)

        # Move project PLANNING -> IN_PROGRESS
        res = eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/transition/",
            {"target_status": "IN_PROGRESS"},
            format="json",
        )
        self.assertEqual(res.status_code, 200)

        # Cannot deliver before milestones are APPROVED
        premature = eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/transition/",
            {"target_status": "DELIVERED"},
            format="json",
        )
        self.assertEqual(premature.status_code, 409)

        # Start -> Submit -> Request changes -> Submit -> Engineer override without note fails (400)
        self.assertEqual(
            eng_api.post(
                f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/start/"
            ).status_code,
            200,
        )
        self.assertEqual(
            eng_api.post(
                f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/submit/"
            ).status_code,
            200,
        )
        self.assertEqual(
            client_api.post(
                f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/request-changes/",
                {"comment": "Please adjust export columns."},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            eng_api.post(
                f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/submit/"
            ).status_code,
            200,
        )
        no_note = eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/approve/",
            {"comment": ""},
            format="json",
        )
        self.assertEqual(no_note.status_code, 400)

        # Client approves milestone -> progress becomes 100%
        approved = client_api.post(
            f"/api/v1/projects/{self.project.public_id}/milestones/{self.milestone.public_id}/approve/",
            {"comment": "Approved!"},
            format="json",
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(MilestoneApproval.objects.count(), 2)
        self.assertEqual(
            client_api.get(f"/api/v1/projects/{self.project.public_id}/").json()["progress"],
            100,
        )

        # Now DELIVERED succeeds, and COMPLETED auto-closes originating ServiceRequest (WON -> CLOSED)
        self.assertEqual(
            eng_api.post(
                f"/api/v1/projects/{self.project.public_id}/transition/",
                {"target_status": "DELIVERED"},
                format="json",
            ).status_code,
            200,
        )
        completed = client_api.post(
            f"/api/v1/projects/{self.project.public_id}/complete/",
            {},
            format="json",
        )
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.json()["status"], Project.Status.COMPLETED)
        self.req.refresh_from_db()
        self.assertEqual(self.req.status, ServiceRequest.Status.CLOSED)

    def test_internal_visibility_isolation_and_change_requests(self):
        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)
        client_a_api = APIClient()
        client_a_api.force_authenticate(user=self.client_a)
        client_b_api = APIClient()
        client_b_api.force_authenticate(user=self.client_b)

        # Create 1 INTERNAL and 1 CLIENT task
        eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/tasks/",
            {"title": "Secret Internal Task", "visibility": Visibility.INTERNAL},
            format="json",
        )
        eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/tasks/",
            {"title": "Client Visible Task", "visibility": Visibility.CLIENT},
            format="json",
        )
        self.assertEqual(
            eng_api.get(f"/api/v1/projects/{self.project.public_id}/tasks/").json()["count"],
            2,
        )
        client_tasks = client_a_api.get(f"/api/v1/projects/{self.project.public_id}/tasks/").json()
        self.assertEqual(client_tasks["count"], 1)
        self.assertEqual(client_tasks["results"][0]["title"], "Client Visible Task")
        self.assertEqual(
            client_b_api.get(f"/api/v1/projects/{self.project.public_id}/tasks/").status_code,
            404,
        )

        # Create 1 INTERNAL and 1 CLIENT update
        eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/updates/",
            {"title": "Internal Note", "body": "Private", "visibility": Visibility.INTERNAL},
            format="json",
        )
        eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/updates/",
            {"title": "Weekly Update", "body": "On track", "visibility": Visibility.CLIENT},
            format="json",
        )
        client_updates = client_a_api.get(
            f"/api/v1/projects/{self.project.public_id}/updates/"
        ).json()
        self.assertEqual(client_updates["count"], 1)
        self.assertEqual(client_updates["results"][0]["title"], "Weekly Update")

        # Change request -> Draft hidden from client -> Send -> Client accepts -> adds milestone
        cr = eng_api.post(
            f"/api/v1/projects/{self.project.public_id}/change-requests/",
            {
                "title": "Add Analytics Export",
                "description": "Add PDF export to dashboard.",
                "amount_delta": "500.00",
                "days_delta": 5,
                "milestone_changes": [{"title": "Analytics Export Milestone", "amount": "500.00"}],
            },
            format="json",
        ).json()
        self.assertEqual(
            client_a_api.get(f"/api/v1/projects/{self.project.public_id}/change-requests/").json()[
                "count"
            ],
            0,
        )
        self.assertEqual(
            eng_api.post(f"/api/v1/change-requests/{cr['public_id']}/send/").status_code,
            200,
        )
        self.assertEqual(
            client_b_api.post(f"/api/v1/change-requests/{cr['public_id']}/accept/").status_code,
            404,
        )
        acc = client_a_api.post(f"/api/v1/change-requests/{cr['public_id']}/accept/")
        self.assertEqual(acc.status_code, 200)
        self.assertEqual(self.project.milestones.count(), 2)
        self.assertTrue(
            ProjectActivity.objects.filter(
                project=self.project, activity_type="CHANGE_REQUEST_ACCEPTED"
            ).exists()
        )
        self.assertTrue(AuditLog.objects.filter(action="CHANGE_REQUEST_ACCEPTED").exists())
