from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.services import create_engineer_account, register_client
from apps.engagements.models import ServiceRequest
from apps.engagements.services import create_service_request
from apps.proposals.services import accept_proposal, create_proposal, send_proposal

DEV_PASSWORD = "DevBridge!123"


class Command(BaseCommand):
    help = "Idempotently seed local development data (engineer, clients, requests, proposals, project)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow running even when DEBUG is False.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to seed sample data when DEBUG=False. Pass --force to override."
            )

        engineer = User.objects.filter(role=User.Role.ENGINEER).first()
        if engineer is None:
            engineer = create_engineer_account(
                email="engineer@devbridge.local",
                password=DEV_PASSWORD,
                display_name="DevBridge Engineer",
            )
            self.stdout.write(f"Created engineer: {engineer.email}")
        else:
            self.stdout.write(f"Using existing engineer: {engineer.email}")

        client1 = User.objects.filter(email="client1@example.com").first()
        if client1 is None:
            client1 = register_client(
                email="client1@example.com",
                full_name="Tendai Moyo",
                company_name="Savannah Logistics",
                password=DEV_PASSWORD,
            )
            self.stdout.write(f"Created client: {client1.email}")

        client2 = User.objects.filter(email="client2@example.com").first()
        if client2 is None:
            client2 = register_client(
                email="client2@example.com",
                full_name="Rumbidzai Chikwanda",
                company_name="Harare Retail Group",
                password=DEV_PASSWORD,
            )
            self.stdout.write(f"Created client: {client2.email}")

        if ServiceRequest.objects.exists():
            self.stdout.write(
                self.style.WARNING(
                    "Sample service requests already exist — skipping workflow seed."
                )
            )
            return

        # 1. Submitted request awaiting review
        create_service_request(
            client=client1,
            title="Fleet Maintenance Tracker",
            description="Web app to schedule vehicle servicing and log workshop costs.",
            budget_range=ServiceRequest.BudgetRange.RANGE_1K_5K,
            timeline="4–6 weeks",
        )

        # 2. Request with a Sent proposal ready for client review
        req_proposal = create_service_request(
            client=client1,
            title="Customer Order Portal",
            description="Self-service B2B ordering portal with live shipment status.",
            budget_range=ServiceRequest.BudgetRange.RANGE_5K_15K,
            timeline="6 weeks",
        )
        prop_sent = create_proposal(
            engineer=engineer,
            service_request=req_proposal,
            title="B2B Order Portal — MVP Proposal",
            scope="Responsive portal with product catalogue, order placement, and status tracking.",
            assumptions="Catalogue data provided in CSV format.",
            exclusions="ERP accounting integration (planned for Phase 2).",
            total_amount=Decimal("6500.00"),
            currency="USD",
            estimated_days=35,
            terms="40% kick-off, 30% prototype approval, 30% final delivery.",
            valid_until=timezone.localdate() + timedelta(days=14),
            deliverables=[
                {"title": "Django REST API & MySQL Schema", "description": "Core backend"},
                {"title": "React Client Portal", "description": "Responsive web interface"},
            ],
            milestones=[
                {
                    "title": "Discovery & Architecture",
                    "amount": Decimal("1500.00"),
                    "estimated_days": 7,
                },
                {"title": "Core Ordering Flow", "amount": Decimal("3000.00"), "estimated_days": 18},
                {
                    "title": "UAT & Deployment Handover",
                    "amount": Decimal("2000.00"),
                    "estimated_days": 10,
                },
            ],
        )
        send_proposal(engineer=engineer, proposal=prop_sent)

        # 3. Accepted proposal converted into an active Project for client2
        req_won = create_service_request(
            client=client2,
            title="Store Inventory & Reorder Alerts",
            description="Centralised stock dashboard across 5 retail branches.",
            budget_range=ServiceRequest.BudgetRange.RANGE_5K_15K,
            timeline="5 weeks",
        )
        prop_won = create_proposal(
            engineer=engineer,
            service_request=req_won,
            title="Multi-Branch Inventory Dashboard",
            scope="Real-time branch stock visibility with automated low-stock email alerts.",
            total_amount=Decimal("4800.00"),
            currency="USD",
            estimated_days=28,
            valid_until=timezone.localdate() + timedelta(days=10),
            milestones=[
                {
                    "title": "Data Model & Import Pipeline",
                    "amount": Decimal("1800.00"),
                    "estimated_days": 10,
                },
                {
                    "title": "Branch Dashboard & Alerts",
                    "amount": Decimal("3000.00"),
                    "estimated_days": 18,
                },
            ],
        )
        send_proposal(engineer=engineer, proposal=prop_won)
        accept_proposal(
            client=client2, proposal=prop_won, comments="Approved to start immediately."
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded local dev data successfully (password for dev accounts: DevBridge!123)."
            )
        )
