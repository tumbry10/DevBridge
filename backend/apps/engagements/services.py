"""Service request domain services."""

from __future__ import annotations

from datetime import date

from django.db import transaction

from apps.accounts.models import User
from apps.core.exceptions import ForbiddenError
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.engagements.models import ServiceRequest
from apps.notifications.services import enqueue_email


def create_service_request(
    *,
    client: User,
    title: str,
    description: str,
    requirements: str = "",
    budget_range: str = ServiceRequest.BudgetRange.NOT_SURE,
    timeline: str = "",
    expected_deadline: date | None = None,
) -> ServiceRequest:
    """Create a submitted ServiceRequest with a transactional REQ-YYYY-NNNN reference."""
    if not client.is_client:
        raise ForbiddenError("Only client accounts can submit service requests.")

    with transaction.atomic():
        reference = generate_reference(ReferenceCounter.Prefix.REQUEST)
        service_request = ServiceRequest.objects.create(
            reference=reference,
            client=client,
            title=title.strip(),
            description=description.strip(),
            requirements=requirements.strip(),
            budget_range=budget_range,
            timeline=timeline.strip(),
            expected_deadline=expected_deadline,
            status=ServiceRequest.Status.SUBMITTED,
            is_draft=False,
        )

        enqueue_email(
            recipient_email=client.email,
            subject=f"DevBridge: Request {reference} received",
            body_text=(
                f"Your service request '{service_request.title}' ({reference}) has been received. "
                "We will review it and respond shortly."
            ),
            event_type="SERVICE_REQUEST_CONFIRMATION",
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            enqueue_email(
                recipient_email=engineer.email,
                subject=f"New service request: {reference} — {service_request.title}",
                body_text=(
                    f"Client {client.email} submitted request {reference}: "
                    f"{service_request.title}."
                ),
                event_type="SERVICE_REQUEST_SUBMITTED",
            )

        return service_request
