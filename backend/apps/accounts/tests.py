from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import ClientProfile, EngineerProfile, User
from apps.accounts.permissions import IsClient, IsEngineer
from apps.accounts.services import create_engineer_account, register_client
from apps.core.exceptions import ConflictError
from apps.core.scoping import scope_for_user


class AccountServiceTests(TestCase):
    def test_create_engineer_enforces_single_engineer(self):
        engineer = create_engineer_account(
            email="eng@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.assertEqual(engineer.role, User.Role.ENGINEER)
        self.assertTrue(engineer.is_staff)
        self.assertTrue(engineer.is_superuser)
        self.assertTrue(EngineerProfile.objects.filter(user=engineer).exists())

        with self.assertRaises(ConflictError):
            create_engineer_account(
                email="second@devbridge.local",
                password="StrongPassword!123",
                display_name="Second Engineer",
            )

    def test_create_engineer_management_command(self):
        out = StringIO()
        call_command(
            "create_engineer",
            email="owner@devbridge.local",
            password="StrongPassword!123",
            display_name="DevBridge Owner",
            stdout=out,
        )
        self.assertIn("owner@devbridge.local", out.getvalue())

        with self.assertRaises(CommandError):
            call_command(
                "create_engineer",
                email="other@devbridge.local",
                password="StrongPassword!123",
                display_name="Other",
            )

    def test_register_client_supports_optional_password(self):
        client_user = register_client(
            email="magic@example.com",
            full_name="Magic Client",
        )
        self.assertEqual(client_user.role, User.Role.CLIENT)
        self.assertFalse(client_user.has_usable_password())
        self.assertTrue(ClientProfile.objects.filter(user=client_user).exists())


class SessionAuthApiTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.engineer = create_engineer_account(
            email="engineer@devbridge.local",
            password="StrongPassword!123",
            display_name="Engineer One",
        )

    def _get_csrf_token(self) -> str:
        res = self.client.get("/api/v1/auth/csrf/")
        self.assertEqual(res.status_code, 200)
        return res.cookies["csrftoken"].value

    def test_me_requires_authentication(self):
        res = self.client.get("/api/v1/auth/me/")
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["error"]["code"], "AUTHENTICATION_FAILED")

    def test_register_login_me_logout_with_csrf(self):
        csrf_token = self._get_csrf_token()

        # Register without CSRF header must fail
        no_csrf = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": "alice@example.com",
                "full_name": "Alice Smith",
                "password": "StrongPassword!123",
            },
            format="json",
        )
        self.assertEqual(no_csrf.status_code, 403)

        # Register with CSRF header succeeds and logs user in
        reg = self.client.post(
            "/api/v1/auth/register/",
            {
                "email": "alice@example.com",
                "full_name": "Alice Smith",
                "company_name": "Acme Ltd",
                "password": "StrongPassword!123",
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(reg.status_code, 201)
        body = reg.json()
        self.assertEqual(body["email"], "alice@example.com")
        self.assertEqual(body["role"], "CLIENT")
        self.assertNotIn("id", body)
        self.assertIn("public_id", body)

        # /me returns logged-in client
        me_res = self.client.get("/api/v1/auth/me/")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["email"], "alice@example.com")

        # Logout clears session
        csrf_token = self._get_csrf_token()
        logout_res = self.client.post(
            "/api/v1/auth/logout/",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/auth/me/").status_code, 403)

        # Engineer login succeeds
        csrf_token = self._get_csrf_token()
        login_res = self.client.post(
            "/api/v1/auth/login/",
            {
                "email": "engineer@devbridge.local",
                "password": "StrongPassword!123",
            },
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(login_res.status_code, 200)
        self.assertEqual(login_res.json()["role"], "ENGINEER")

    def test_invalid_or_anonymised_login_returns_generic_error(self):
        client_user = register_client(
            email="anon@example.com",
            full_name="Anon Client",
            password="StrongPassword!123",
        )
        client_user.anonymised_at = timezone.now()
        client_user.save(update_fields=["anonymised_at"])

        csrf_token = self._get_csrf_token()
        wrong = self.client.post(
            "/api/v1/auth/login/",
            {"email": "nonexistent@example.com", "password": "wrong"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        anonymised = self.client.post(
            "/api/v1/auth/login/",
            {"email": "anon@example.com", "password": "StrongPassword!123"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(wrong.status_code, 401)
        self.assertEqual(anonymised.status_code, 401)
        self.assertEqual(wrong.json()["error"]["message"], anonymised.json()["error"]["message"])

    def test_role_permissions_and_scoping(self):
        client_a = register_client(email="a@example.com", full_name="Client A")
        client_b = register_client(email="b@example.com", full_name="Client B")

        class DummyRequest:
            def __init__(self, user):
                self.user = user

        self.assertTrue(IsEngineer().has_permission(DummyRequest(self.engineer), None))
        self.assertFalse(IsEngineer().has_permission(DummyRequest(client_a), None))
        self.assertTrue(IsClient().has_permission(DummyRequest(client_a), None))
        self.assertFalse(IsClient().has_permission(DummyRequest(self.engineer), None))

        qs = ClientProfile.objects.all()
        scoped_a = scope_for_user(qs, client_a, owner_field="user")
        scoped_eng = scope_for_user(qs, self.engineer, owner_field="user")

        self.assertEqual(list(scoped_a.values_list("user_id", flat=True)), [client_a.id])
        self.assertEqual(scoped_eng.count(), 2)
        self.assertNotIn(client_b.id, list(scoped_a.values_list("user_id", flat=True)))

    def test_client_data_export_and_pii_anonymisation(self):
        from apps.audit_logs.models import AuditLog
        from apps.engagements.models import ServiceRequest
        from apps.engagements.services import create_service_request

        client_user = register_client(
            email="privacy@example.com",
            full_name="Privacy Client",
            company_name="Private Co",
            password="StrongPassword!123",
        )
        req = create_service_request(
            client=client_user,
            title="Retained Business Record",
            description="Must stay intact after anonymisation.",
        )

        api = APIClient()
        api.force_authenticate(user=client_user)

        export_res = api.post("/api/v1/profile/export/")
        self.assertEqual(export_res.status_code, 200)
        self.assertEqual(export_res.json()["account"]["email"], "privacy@example.com")
        self.assertEqual(len(export_res.json()["requests"]), 1)

        # Requires explicit confirm=True
        self.assertEqual(
            api.post("/api/v1/profile/delete-request/", {}, format="json").status_code, 400
        )

        del_res = api.post(
            "/api/v1/profile/delete-request/",
            {"confirm": True},
            format="json",
        )
        self.assertEqual(del_res.status_code, 200)

        client_user.refresh_from_db()
        self.assertFalse(client_user.is_active)
        self.assertIsNotNone(client_user.anonymised_at)
        self.assertTrue(client_user.email.endswith("@anonymised.local"))
        self.assertEqual(client_user.client_profile.full_name, "Deleted Client")
        self.assertEqual(client_user.client_profile.company_name, "")
        # Business record & audit log preserved
        self.assertTrue(ServiceRequest.objects.filter(pk=req.pk).exists())
        self.assertTrue(AuditLog.objects.filter(action="CLIENT_ACCOUNT_ANONYMISED").exists())

    def test_magic_link_login_guest_verification_and_profile_update(self):
        from apps.accounts.models import MagicLinkToken
        from apps.accounts.services import issue_magic_link
        from apps.engagements.models import ServiceRequest
        from apps.engagements.services import submit_guest_request

        # Guest submits request -> UNVERIFIED + magic link
        guest_req, raw_token = submit_guest_request(
            guest_name="Guest Visitor",
            guest_email="guest@example.com",
            title="Guest Website Redesign",
            description="Need a fresh responsive site.",
            consent=True,
        )
        self.assertEqual(guest_req.status, ServiceRequest.Status.UNVERIFIED)
        self.assertIsNotNone(raw_token)

        csrf_token = self._get_csrf_token()
        consume_res = self.client.post(
            "/api/v1/auth/magic-link/consume/",
            {"token": raw_token},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(consume_res.status_code, 200)
        self.assertEqual(consume_res.json()["user"]["email"], "guest@example.com")
        guest_req.refresh_from_db()
        self.assertEqual(guest_req.status, ServiceRequest.Status.SUBMITTED)
        self.assertIsNotNone(guest_req.client)

        # Single-use reuse must be rejected (400)
        csrf_token = self._get_csrf_token()
        reuse = self.client.post(
            "/api/v1/auth/magic-link/consume/",
            {"token": raw_token},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(reuse.status_code, 400)

        # Profile GET & PATCH work for authenticated client
        prof_res = self.client.patch(
            "/api/v1/profile/",
            {"full_name": "Guest Updated", "company_name": "Harare Studio"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(prof_res.status_code, 200)
        self.assertEqual(prof_res.json()["full_name"], "Guest Updated")

        # Expired magic link rejected
        tok_obj, expired_raw = issue_magic_link(
            email="guest@example.com",
            purpose=MagicLinkToken.Purpose.LOGIN,
        )
        MagicLinkToken.objects.filter(pk=tok_obj.pk).update(
            expires_at=timezone.now() - timezone.timedelta(minutes=1)
        )
        exp_res = self.client.post(
            "/api/v1/auth/magic-link/consume/",
            {"token": expired_raw},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(exp_res.status_code, 400)
