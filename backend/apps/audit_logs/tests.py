from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ForbiddenError


class AuditLogTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng-audit@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_user = register_client(
            email="client-audit@example.com",
            full_name="Client Audit",
            password="StrongPassword!123",
        )

    def test_audit_log_is_append_only_and_engineer_only(self):
        entry = record_audit_log(
            actor=self.engineer,
            action="TEST_ACTION",
            object_type="ServiceRequest",
            object_id="1234",
            description="Test entry",
        )
        with self.assertRaises(ForbiddenError):
            entry.delete()

        client_api = APIClient()
        client_api.force_authenticate(user=self.client_user)
        self.assertEqual(client_api.get("/api/v1/workspace/audit-logs/").status_code, 403)

        eng_api = APIClient()
        eng_api.force_authenticate(user=self.engineer)
        res = eng_api.get("/api/v1/workspace/audit-logs/?action=TEST_ACTION")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["count"], 1)
