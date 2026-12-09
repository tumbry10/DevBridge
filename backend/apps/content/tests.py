from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.services import create_engineer_account
from apps.audit_logs.models import AuditLog
from apps.content.models import (
    FAQ,
    Education,
    Experience,
    IntakeQuestion,
    PortfolioProject,
    Service,
    ServiceCategory,
    SiteSettings,
    Skill,
    Technology,
    Testimonial,
)
from apps.engagements.models import Enquiry
from apps.notifications.models import EmailOutbox, Notification


class PublicWebsiteAndContentTests(TestCase):
    def setUp(self):
        self.engineer = create_engineer_account(
            email="eng-public@devbridge.local",
            password="StrongPassword!123",
            display_name="Tumbry Engineer",
        )
        SiteSettings.objects.create(site_name="DevBridge")
        self.cat = ServiceCategory.objects.create(name="Web Systems", slug="web-systems")
        self.pub_service = Service.objects.create(
            category=self.cat,
            title="Custom Web Portal",
            slug="custom-web-portal",
            summary="Tailored portals for growing teams.",
            description="Full-stack Django and React delivery.",
            starting_price=Decimal("3500.00"),
            estimated_days=30,
            is_featured=True,
            is_published=True,
        )
        IntakeQuestion.objects.create(
            service=self.pub_service,
            label="How many user roles do you need?",
            field_type=IntakeQuestion.FieldType.TEXT,
            is_required=True,
        )
        self.draft_service = Service.objects.create(
            category=self.cat,
            title="Secret Unpublished Service",
            slug="secret-unpublished-service",
            summary="Internal draft",
            description="Hidden",
            is_published=False,
        )
        self.tech_django = Technology.objects.create(
            name="Django", slug="django", category="Backend"
        )
        self.pub_project = PortfolioProject.objects.create(
            title="Logistics Portal",
            slug="logistics-portal",
            summary="Fleet tracking system.",
            problem="Manual spreadsheets caused delays.",
            solution="Built a Django + MySQL portal.",
            result="Cut dispatch time by 40%.",
            completion_date=date(2026, 6, 1),
            is_featured=True,
            is_published=True,
        )
        self.pub_project.technologies.add(self.tech_django)
        self.draft_project = PortfolioProject.objects.create(
            title="Hidden Case Study",
            slug="hidden-case-study",
            summary="Draft",
            problem="P",
            solution="S",
            result="R",
            is_published=False,
        )
        Skill.objects.create(name="Python", category="Backend")
        Experience.objects.create(
            role_title="Lead Engineer",
            organisation="DevBridge",
            start_date=date(2023, 1, 1),
            is_published=True,
        )
        Education.objects.create(
            qualification="BSc Computer Science",
            institution="University of Zimbabwe",
            start_year=2018,
            end_year=2022,
            is_published=True,
        )
        Testimonial.objects.create(
            author_name="Tendai Moyo",
            company="Savannah Logistics",
            quote="Delivered on schedule and beyond expectations.",
            is_published=True,
        )
        FAQ.objects.create(
            question="How do proposals work?",
            answer="Every proposal includes clear scope and milestones.",
            is_published=True,
        )

    def test_public_pages_render_and_hide_unpublished_records(self):
        for url in (
            "/",
            "/about/",
            "/services/",
            "/services/custom-web-portal/",
            "/portfolio/",
            "/portfolio/?technology=django",
            "/portfolio/logistics-portal/",
            "/process/",
            "/contact/",
            "/sitemap.xml",
            "/robots.txt",
        ):
            res = self.client.get(url)
            self.assertEqual(res.status_code, 200, msg=f"Failed URL: {url}")

        services_html = self.client.get("/services/").content.decode()
        self.assertIn("Custom Web Portal", services_html)
        self.assertNotIn("Secret Unpublished Service", services_html)
        self.assertEqual(self.client.get("/services/secret-unpublished-service/").status_code, 404)

        portfolio_html = self.client.get("/portfolio/").content.decode()
        self.assertIn("Logistics Portal", portfolio_html)
        self.assertNotIn("Hidden Case Study", portfolio_html)
        self.assertEqual(self.client.get("/portfolio/hidden-case-study/").status_code, 404)

        sitemap_xml = self.client.get("/sitemap.xml").content.decode()
        self.assertIn("/services/custom-web-portal/", sitemap_xml)
        self.assertNotIn("secret-unpublished-service", sitemap_xml)

    def test_public_json_apis_and_enquiry_flow(self):
        api = APIClient()

        svc_res = api.get("/api/v1/public/services/")
        self.assertEqual(svc_res.status_code, 200)
        self.assertEqual(svc_res.json()["count"], 1)

        q_res = api.get("/api/v1/public/services/custom-web-portal/intake-questions/")
        self.assertEqual(q_res.status_code, 200)
        self.assertEqual(len(q_res.json()), 1)

        port_res = api.get("/api/v1/public/portfolio/?technology=django")
        self.assertEqual(port_res.status_code, 200)
        self.assertEqual(port_res.json()["count"], 1)

        # Honeypot filled -> rejected 400
        spam = api.post(
            "/api/v1/public/enquiries/",
            {
                "name": "Bot",
                "email": "bot@spam.test",
                "subject": "Spam",
                "message": "Buy now",
                "consent": True,
                "website": "http://spam.test",
            },
            format="json",
        )
        self.assertEqual(spam.status_code, 400)
        self.assertEqual(spam.json()["error"]["code"], "SPAM_DETECTED")

        # Valid enquiry -> ENQ reference + UTM + engineer notification + audit log
        ok = api.post(
            "/api/v1/public/enquiries/",
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "company": "Acme",
                "subject": "API Integration",
                "message": "Looking for help connecting two systems.",
                "consent": True,
                "utm_source": "linkedin",
                "utm_campaign": "q4",
            },
            format="json",
        )
        self.assertEqual(ok.status_code, 201)
        self.assertTrue(ok.json()["reference"].startswith("ENQ-"))
        enq = Enquiry.objects.get(public_id=ok.json()["public_id"])
        self.assertEqual(enq.utm_source, "linkedin")
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.engineer, event_type="PUBLIC_ENQUIRY_SUBMITTED"
            ).exists()
        )
        self.assertTrue(
            EmailOutbox.objects.filter(
                recipient_email=self.engineer.email, event_type="PUBLIC_ENQUIRY_SUBMITTED"
            ).exists()
        )
        self.assertTrue(AuditLog.objects.filter(action="PUBLIC_ENQUIRY_SUBMITTED").exists())

        # Contact HTML form POST also creates an Enquiry
        form_res = self.client.post(
            "/contact/",
            {
                "name": "Web Visitor",
                "email": "visitor@example.com",
                "subject": "Website Question",
                "message": "Do you build mobile-responsive dashboards?",
                "consent": "on",
                "utm_source": "google",
            },
        )
        self.assertEqual(form_res.status_code, 200)
        self.assertIn("Enquiry Received (ENQ-", form_res.content.decode())
