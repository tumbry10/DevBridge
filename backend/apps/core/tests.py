from django.test import TestCase
from rest_framework.exceptions import ValidationError

from apps.core.exceptions import ConflictError, ValidationDomainError, custom_exception_handler
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference


class HealthCheckTests(TestCase):
    def test_health_check_returns_ok(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "database": "connected"},
        )


class ReferenceCounterTests(TestCase):
    def test_generate_reference_increments_and_resets_per_year(self):
        ref1 = generate_reference(ReferenceCounter.Prefix.REQUEST, year=2026)
        ref2 = generate_reference(ReferenceCounter.Prefix.REQUEST, year=2026)
        ref_next_year = generate_reference(ReferenceCounter.Prefix.REQUEST, year=2027)
        ref_proposal = generate_reference(ReferenceCounter.Prefix.PROPOSAL, year=2026)

        self.assertEqual(ref1, "REQ-2026-0001")
        self.assertEqual(ref2, "REQ-2026-0002")
        self.assertEqual(ref_next_year, "REQ-2027-0001")
        self.assertEqual(ref_proposal, "PRP-2026-0001")

    def test_generate_reference_rejects_invalid_prefix(self):
        with self.assertRaises(ValidationDomainError):
            generate_reference("BAD", year=2026)


class ExceptionHandlerTests(TestCase):
    def test_domain_error_uses_standard_envelope(self):
        exc = ConflictError(
            "Cannot transition request from CLOSED to IN_REVIEW.",
            code="INVALID_STATE_TRANSITION",
        )
        response = custom_exception_handler(exc, {})
        self.assertIsNotNone(response)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.data,
            {
                "error": {
                    "code": "INVALID_STATE_TRANSITION",
                    "message": "Cannot transition request from CLOSED to IN_REVIEW.",
                    "fields": {},
                }
            },
        )

    def test_validation_error_populates_fields(self):
        exc = ValidationError({"email": ["Enter a valid email address."]})
        response = custom_exception_handler(exc, {})
        self.assertIsNotNone(response)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")
        self.assertEqual(
            response.data["error"]["fields"],
            {"email": ["Enter a valid email address."]},
        )


class WorkspaceApiTests(TestCase):
    def setUp(self):
        from rest_framework.test import APIClient

        from apps.accounts.services import create_engineer_account, register_client

        self.engineer = create_engineer_account(
            email="eng-ws@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_user = register_client(
            email="client-ws@example.com",
            full_name="Workspace Client",
            password="StrongPassword!123",
        )
        self.eng_api = APIClient()
        self.eng_api.force_authenticate(user=self.engineer)
        self.client_api = APIClient()
        self.client_api.force_authenticate(user=self.client_user)

    def test_client_is_forbidden_from_all_workspace_endpoints(self):
        for url in (
            "/api/v1/workspace/today/",
            "/api/v1/workspace/pipeline/",
            "/api/v1/workspace/reports/",
            "/api/v1/workspace/enquiries/",
            "/api/v1/workspace/clients/",
            "/api/v1/workspace/proposal-templates/",
            "/api/v1/workspace/canned-replies/",
            "/api/v1/workspace/audit-logs/",
        ):
            self.assertEqual(self.client_api.get(url).status_code, 403, msg=f"Leaked {url}")

    def test_enquiry_convert_client_invite_templates_canned_and_reports(self):
        from apps.engagements.services import submit_enquiry

        enq = submit_enquiry(
            name="Lead Contact",
            email="lead@example.com",
            company="Lead Co",
            subject="Need ERP API",
            message="Connect ERP to portal.",
            consent=True,
            utm_source="referral",
        )

        # Convert enquiry -> creates client + request + invite magic link
        conv_res = self.eng_api.post(f"/api/v1/workspace/enquiries/{enq.public_id}/convert/")
        self.assertEqual(conv_res.status_code, 200)
        self.assertEqual(conv_res.json()["enquiry"]["status"], "CONVERTED")
        self.assertTrue(conv_res.json()["request"]["reference"].startswith("REQ-"))
        # Re-converting fails with 409
        self.assertEqual(
            self.eng_api.post(f"/api/v1/workspace/enquiries/{enq.public_id}/convert/").status_code,
            409,
        )

        # Invite offline client + update private internal notes
        inv_res = self.eng_api.post(
            "/api/v1/workspace/clients/invite/",
            {
                "email": "offline@example.com",
                "full_name": "Offline Client",
                "company_name": "Offline Ltd",
                "internal_notes": "VIP referral",
            },
            format="json",
        )
        self.assertEqual(inv_res.status_code, 201)
        cid = inv_res.json()["public_id"]
        notes_res = self.eng_api.patch(
            f"/api/v1/workspace/clients/{cid}/notes/",
            {"internal_notes": "Updated private note"},
            format="json",
        )
        self.assertEqual(notes_res.status_code, 200)
        self.assertEqual(notes_res.json()["internal_notes"], "Updated private note")

        # Proposal template & canned reply CRUD
        tpl_res = self.eng_api.post(
            "/api/v1/workspace/proposal-templates/",
            {"name": "Standard Portal", "default_scope": "Full stack portal."},
            format="json",
        )
        self.assertEqual(tpl_res.status_code, 201)
        cr_res = self.eng_api.post(
            "/api/v1/workspace/canned-replies/",
            {"title": "Kick-off Welcome", "category": "Onboarding", "body": "Welcome aboard!"},
            format="json",
        )
        self.assertEqual(cr_res.status_code, 201)

        # Today, Pipeline, and Reports return expected structures
        today_res = self.eng_api.get("/api/v1/workspace/today/")
        self.assertEqual(today_res.status_code, 200)
        self.assertIn("new_requests", today_res.json())

        pipe_res = self.eng_api.get("/api/v1/workspace/pipeline/")
        self.assertEqual(pipe_res.status_code, 200)
        self.assertIn("SUBMITTED", pipe_res.json()["stages"])

        rep_res = self.eng_api.get("/api/v1/workspace/reports/")
        self.assertEqual(rep_res.status_code, 200)
        self.assertEqual(rep_res.json()["utm_sources"][0]["utm_source"], "referral")
