import tempfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account, register_client
from apps.engagements.services import create_service_request
from apps.projects.models import Visibility


class DocumentSecurityTests(TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp_dir.cleanup)
        self.engineer = create_engineer_account(
            email="eng-doc@devbridge.local",
            password="StrongPassword!123",
            display_name="Lead Engineer",
        )
        self.client_a = register_client(
            email="doc-a@example.com",
            full_name="Client A",
            password="StrongPassword!123",
        )
        self.client_b = register_client(
            email="doc-b@example.com",
            full_name="Client B",
            password="StrongPassword!123",
        )
        self.req_a = create_service_request(
            client=self.client_a,
            title="Doc Upload Request",
            description="Test private document storage.",
        )

    def test_upload_magic_bytes_versioning_visibility_and_idor(self):
        with override_settings(PRIVATE_MEDIA_ROOT=Path(self.tmp_dir.name)):
            eng_api = APIClient()
            eng_api.force_authenticate(user=self.engineer)
            client_a_api = APIClient()
            client_a_api.force_authenticate(user=self.client_a)
            client_b_api = APIClient()
            client_b_api.force_authenticate(user=self.client_b)

            # Spoofed executable renamed to .pdf must be rejected
            spoofed = SimpleUploadedFile(
                "malware.pdf", b"MZ\x90\x00\x03\x00\x00\x00", content_type="application/pdf"
            )
            bad = client_a_api.post(
                "/api/v1/documents/",
                {"file": spoofed, "request_public_id": str(self.req_a.public_id), "title": "Bad"},
                format="multipart",
            )
            self.assertEqual(bad.status_code, 400)

            # Valid PDF upload by Client A succeeds
            valid_pdf = SimpleUploadedFile(
                "brief.pdf",
                b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n%%EOF",
                content_type="application/pdf",
            )
            created = client_a_api.post(
                "/api/v1/documents/",
                {
                    "file": valid_pdf,
                    "request_public_id": str(self.req_a.public_id),
                    "title": "Brief",
                },
                format="multipart",
            )
            self.assertEqual(created.status_code, 201)
            doc_id = created.json()["public_id"]

            # Add version 2 (plain text CSV)
            v2_file = SimpleUploadedFile("data.csv", b"col1,col2\n1,2\n", content_type="text/csv")
            v2 = client_a_api.post(
                f"/api/v1/documents/{doc_id}/versions/",
                {"file": v2_file},
                format="multipart",
            )
            self.assertEqual(v2.status_code, 201)
            self.assertEqual(v2.json()["version_number"], 2)

            # Client A can download; Client B gets 404 (IDOR)
            dl_a = client_a_api.get(f"/api/v1/documents/{doc_id}/download/")
            self.addCleanup(dl_a.close)
            self.assertEqual(dl_a.status_code, 200)
            self.assertEqual(dl_a["X-Content-Type-Options"], "nosniff")
            self.assertEqual(
                client_b_api.get(f"/api/v1/documents/{doc_id}/download/").status_code, 404
            )

            # Engineer uploads INTERNAL document -> Client A cannot list or download it
            internal_txt = SimpleUploadedFile(
                "notes.txt", b"Internal architecture notes", content_type="text/plain"
            )
            int_doc = eng_api.post(
                "/api/v1/documents/",
                {
                    "file": internal_txt,
                    "request_public_id": str(self.req_a.public_id),
                    "title": "Internal Notes",
                    "visibility": Visibility.INTERNAL,
                },
                format="multipart",
            )
            self.assertEqual(int_doc.status_code, 201)
            int_id = int_doc.json()["public_id"]
            self.assertEqual(
                client_a_api.get(f"/api/v1/documents/{int_id}/download/").status_code, 404
            )
            self.assertEqual(client_a_api.get("/api/v1/documents/").json()["count"], 1)
            self.assertEqual(eng_api.get("/api/v1/documents/").json()["count"], 2)
