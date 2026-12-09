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
