from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from threading import Barrier

from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.engagements.models import ServiceRequest
from apps.engagements.services import create_service_request
from apps.notifications.models import EmailOutbox
from apps.projects.models import Project, ProjectMilestone
from apps.proposals.models import Proposal, ProposalResponse
from apps.proposals.services import accept_proposal, create_proposal, send_proposal


class ProposalAndProjectFlowTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_a = register_client(
            email="clienta@example.com",
            full_name="Client A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="clientb@example.com",
            full_name="Client B",
            password="StrongPassword!123",
        )
        self.req_a = create_service_request(
            client=self.client_a,
            title="Inventory Dashboard",
            description="Build a real-time stock dashboard.",
            budget_range=ServiceRequest.BudgetRange.RANGE_5K_15K,
        )

    def _proposal_payload(self, **overrides):
        payload = {
            "title": "Inventory Dashboard — Phase 1",
            "scope": "Deliver responsive dashboard with role-based access and reporting.",
            "assumptions": "Client provides CSV exports.",
            "exclusions": "Mobile native app.",
            "total_amount": "5000.00",
            "currency": "USD",
            "estimated_days": 30,
            "terms": "50% kick-off, 50% delivery.",
            "valid_until": (timezone.localdate() + timedelta(days=14)).isoformat(),
            "deliverables": [{"title": "Web Application", "description": "Django + React build"}],
            "milestones": [
                {"title": "Architecture & Prototype", "amount": "2000.00", "estimated_days": 10},
                {"title": "Full Delivery", "amount": "3000.00", "estimated_days": 20},
            ],
        }
        payload.update(overrides)
        return payload

    def test_full_happy_path_and_idempotent_accept(self):
        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)
        client_a_api = APIClient()
        client_a_api.force_authenticate(user=self.client_a)

        # Engineer creates Draft proposal
        create_res = eng_api.post(
            f"/api/v1/requests/{self.req_a.public_id}/proposals/",
            self._proposal_payload(),
            format="json",
        )
        self.assertEqual(create_res.status_code, 201)
        prop_data = create_res.json()
        self.assertEqual(prop_data["status"], "DRAFT")
        self.assertEqual(prop_data["version"], 1)

        # Draft proposal is hidden from Client A
        self.assertEqual(
            client_a_api.get(f"/api/v1/requests/{self.req_a.public_id}/proposals/").json()["count"],
            0,
        )
        self.assertEqual(
            client_a_api.get(f"/api/v1/proposals/{prop_data['public_id']}/").status_code,
            404,
        )

        # Engineer sends proposal
        send_res = eng_api.post(f"/api/v1/proposals/{prop_data['public_id']}/send/")
        self.assertEqual(send_res.status_code, 200)
        self.assertEqual(send_res.json()["status"], "SENT")
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.PROPOSAL_SENT)

        # Client A accepts proposal -> creates exactly 1 Project with 2 copied milestones
        accept_res = client_a_api.post(
            f"/api/v1/proposals/{prop_data['public_id']}/accept/",
            {"comments": "Looks great, let's start!"},
            format="json",
        )
        self.assertEqual(accept_res.status_code, 200)
        body = accept_res.json()
        self.assertTrue(body["created"])
        self.assertEqual(body["proposal"]["status"], "ACCEPTED")
        self.assertTrue(body["project"]["reference"].startswith("PRJ-"))
        self.assertEqual(body["project"]["progress"], 0)
        self.assertEqual(len(body["project"]["milestones"]), 2)
        self.assertEqual(ProposalResponse.objects.count(), 1)
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.WON)

        # Repeated accept is idempotent and returns same project
        retry_res = client_a_api.post(
            f"/api/v1/proposals/{prop_data['public_id']}/accept/",
            {},
            format="json",
        )
        self.assertEqual(retry_res.status_code, 200)
        self.assertFalse(retry_res.json()["created"])
        self.assertEqual(
            retry_res.json()["project"]["public_id"],
            body["project"]["public_id"],
        )
        self.assertEqual(Project.objects.count(), 1)
        self.assertEqual(ProjectMilestone.objects.count(), 2)
        self.assertGreaterEqual(EmailOutbox.objects.count(), 5)

    def test_milestone_amount_validation_enforces_sum(self):
        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)

        bad_sum = self._proposal_payload(
            milestones=[
                {"title": "M1", "amount": "1000.00"},
                {"title": "M2", "amount": "1000.00"},
            ]
        )
        res = eng_api.post(
            f"/api/v1/requests/{self.req_a.public_id}/proposals/",
            bad_sum,
            format="json",
        )
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "VALIDATION_ERROR")

    def test_sending_new_version_supersedes_prior_sent_proposal(self):
        v1 = create_proposal(
            engineer=self.engineer,
            service_request=self.req_a,
            title="Version 1",
            scope="Initial scope",
            total_amount=Decimal("2000.00"),
            estimated_days=14,
            valid_until=timezone.localdate() + timedelta(days=7),
        )
        send_proposal(engineer=self.engineer, proposal=v1)

        v2 = create_proposal(
            engineer=self.engineer,
            service_request=self.req_a,
            title="Version 2",
            scope="Updated scope",
            total_amount=Decimal("2500.00"),
            estimated_days=18,
            valid_until=timezone.localdate() + timedelta(days=10),
        )
        send_proposal(engineer=self.engineer, proposal=v2)

        v1.refresh_from_db()
        v2.refresh_from_db()
        self.assertEqual(v1.status, Proposal.Status.SUPERSEDED)
        self.assertEqual(v2.status, Proposal.Status.SENT)
        self.assertEqual(v2.version, 2)

    def test_decline_proposal_marks_request_lost(self):
        p = create_proposal(
            engineer=self.engineer,
            service_request=self.req_a,
            title="Proposal to Decline",
            scope="Scope",
            total_amount=Decimal("3000.00"),
            estimated_days=15,
            valid_until=timezone.localdate() + timedelta(days=7),
        )
        send_proposal(engineer=self.engineer, proposal=p)

        client_a_api = APIClient()
        client_a_api.force_authenticate(user=self.client_a)
        res = client_a_api.post(
            f"/api/v1/proposals/{p.public_id}/decline/",
            {"comments": "Budget shifted to next quarter."},
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "DECLINED")
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.LOST)

    def test_cross_client_idor_on_proposals_and_projects(self):
        p = create_proposal(
            engineer=self.engineer,
            service_request=self.req_a,
            title="Confidential Proposal",
            scope="Private scope",
            total_amount=Decimal("4000.00"),
            estimated_days=20,
            valid_until=timezone.localdate() + timedelta(days=10),
        )
        send_proposal(engineer=self.engineer, proposal=p)

        client_b_api = APIClient()
        client_b_api.force_authenticate(user=self.client_b)

        # Client B cannot list, view, accept, or decline Client A's proposal
        self.assertEqual(
            client_b_api.get(f"/api/v1/requests/{self.req_a.public_id}/proposals/").status_code,
            404,
        )
        self.assertEqual(
            client_b_api.get(f"/api/v1/proposals/{p.public_id}/").status_code,
            404,
        )
        self.assertEqual(
            client_b_api.post(f"/api/v1/proposals/{p.public_id}/accept/", {}).status_code,
            404,
        )
        self.assertEqual(
            client_b_api.post(f"/api/v1/proposals/{p.public_id}/decline/", {}).status_code,
            404,
        )

        # Client A accepts -> Client B cannot list or view Client A's project
        _, project, _ = accept_proposal(client=self.client_a, proposal=p)
        self.assertEqual(client_b_api.get("/api/v1/projects/").json()["count"], 0)
        self.assertEqual(
            client_b_api.get(f"/api/v1/projects/{project.public_id}/").status_code,
            404,
        )

        # Client A cannot create or send proposals
        client_a_api = APIClient()
        client_a_api.force_authenticate(user=self.client_a)
        self.assertEqual(
            client_a_api.post(
                f"/api/v1/requests/{self.req_a.public_id}/proposals/",
                self._proposal_payload(),
                format="json",
            ).status_code,
            403,
        )
        self.assertEqual(
            client_a_api.post(f"/api/v1/proposals/{p.public_id}/send/").status_code,
            403,
        )

    def test_draft_edit_delete_immutability_withdraw_extend_and_expiry(self):
        from io import StringIO

        from django.core.management import call_command

        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)

        # Create draft, edit it, and delete it
        d1 = eng_api.post(
            f"/api/v1/requests/{self.req_a.public_id}/proposals/",
            self._proposal_payload(),
            format="json",
        ).json()
        patched = eng_api.patch(
            f"/api/v1/proposals/{d1['public_id']}/",
            {"title": "Updated Draft Title"},
            format="json",
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["title"], "Updated Draft Title")
        self.assertEqual(eng_api.delete(f"/api/v1/proposals/{d1['public_id']}/").status_code, 204)

        # Create new draft, send it -> PATCH and DELETE must fail with 409
        d2 = eng_api.post(
            f"/api/v1/requests/{self.req_a.public_id}/proposals/",
            self._proposal_payload(
                valid_until=(timezone.localdate() - timedelta(days=1)).isoformat()
            ),
            format="json",
        ).json()
        self.assertEqual(
            eng_api.post(f"/api/v1/proposals/{d2['public_id']}/send/").status_code, 200
        )
        self.assertEqual(
            eng_api.patch(
                f"/api/v1/proposals/{d2['public_id']}/", {"title": "No"}, format="json"
            ).status_code,
            409,
        )
        self.assertEqual(eng_api.delete(f"/api/v1/proposals/{d2['public_id']}/").status_code, 409)

        # Daily expire_proposals marks overdue proposal EXPIRED and request LOST
        out = StringIO()
        call_command("expire_proposals", stdout=out)
        self.assertIn("Proposals expired: 1", out.getvalue())
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.LOST)

        # Engineer extends expired proposal -> revives to SENT and reopens request to PROPOSAL_SENT
        new_date = (timezone.localdate() + timedelta(days=10)).isoformat()
        ext = eng_api.post(
            f"/api/v1/proposals/{d2['public_id']}/extend/",
            {"valid_until": new_date, "note": "Client requested extra week"},
            format="json",
        )
        self.assertEqual(ext.status_code, 200)
        self.assertEqual(ext.json()["status"], "SENT")
        self.req_a.refresh_from_db()
        self.assertEqual(self.req_a.status, ServiceRequest.Status.PROPOSAL_SENT)

        # Engineer withdraws SENT proposal
        wd = eng_api.post(
            f"/api/v1/proposals/{d2['public_id']}/withdraw/",
            {"comments": "Scope changed"},
            format="json",
        )
        self.assertEqual(wd.status_code, 200)
        self.assertEqual(wd.json()["status"], "WITHDRAWN")

    def test_proposal_pdf_export_and_idor(self):
        p = create_proposal(
            engineer=self.engineer,
            service_request=self.req_a,
            title="PDF Proposal",
            scope="Deliverable scope for PDF export.",
            total_amount=Decimal("2500.00"),
            estimated_days=14,
            valid_until=timezone.localdate() + timedelta(days=7),
            milestones=[{"title": "Phase 1", "amount": Decimal("2500.00")}],
        )
        client_a_api = APIClient()
        client_a_api.force_authenticate(user=self.client_a)
        client_b_api = APIClient()
        client_b_api.force_authenticate(user=self.client_b)

        # Draft PDF hidden from Client A
        self.assertEqual(client_a_api.get(f"/api/v1/proposals/{p.public_id}/pdf/").status_code, 404)

        send_proposal(engineer=self.engineer, proposal=p)

        # Client A downloads valid PDF; Client B gets 404
        pdf_res = client_a_api.get(f"/api/v1/proposals/{p.public_id}/pdf/")
        self.assertEqual(pdf_res.status_code, 200)
        self.assertEqual(pdf_res["Content-Type"], "application/pdf")
        self.assertTrue(pdf_res.content.startswith(b"%PDF"))
        self.assertEqual(client_b_api.get(f"/api/v1/proposals/{p.public_id}/pdf/").status_code, 404)


class ConcurrentProposalAcceptanceTests(TransactionTestCase):
    """Verify MySQL 8 InnoDB select_for_update() prevents duplicate Projects under concurrency."""

    def test_concurrent_accept_creates_exactly_one_project(self):
        engineer = create_engineer_account(
            email="eng-conc@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        client_user = register_client(
            email="conc-client@example.com",
            full_name="Concurrent Client",
            password="StrongPassword!123",
        )
        req = create_service_request(
            client=client_user,
            title="Concurrent Test Request",
            description="Test concurrent proposal acceptance.",
        )
        proposal = create_proposal(
            engineer=engineer,
            service_request=req,
            title="Concurrent Proposal",
            scope="Scope",
            total_amount=Decimal("1000.00"),
            estimated_days=10,
            valid_until=timezone.localdate() + timedelta(days=7),
            milestones=[{"title": "M1", "amount": Decimal("1000.00")}],
        )
        send_proposal(engineer=engineer, proposal=proposal)

        barrier = Barrier(2)

        def worker():
            try:
                barrier.wait()
                _, project, created = accept_proposal(client=client_user, proposal=proposal)
                return project.public_id, created
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: worker(), range(2)))

        project_ids = {r[0] for r in results}
        created_flags = [r[1] for r in results]

        self.assertEqual(len(project_ids), 1)
        self.assertEqual(created_flags.count(True), 1)
        self.assertEqual(created_flags.count(False), 1)
        self.assertEqual(Project.objects.count(), 1)
        self.assertEqual(ProjectMilestone.objects.count(), 1)
