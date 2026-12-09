"""Proposal domain services including atomic Proposal -> Project conversion."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.accounts.models import User
from apps.core.exceptions import ConflictError, ForbiddenError, ValidationDomainError
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.engagements.models import ServiceRequest
from apps.notifications.services import enqueue_email
from apps.projects.models import Project
from apps.projects.services import create_project_from_proposal
from apps.proposals.models import (
    Proposal,
    ProposalDeliverable,
    ProposalMilestone,
    ProposalResponse,
)

SENDABLE_REQUEST_STATUSES = {
    ServiceRequest.Status.SUBMITTED,
    ServiceRequest.Status.IN_REVIEW,
    ServiceRequest.Status.AWAITING_CLIENT,
    ServiceRequest.Status.PROPOSAL_SENT,
}


def _validate_milestone_amounts(milestones: list[dict], total_amount: Decimal) -> None:
    """Enforce C-6: milestone amounts are optional, but if any is set all must sum to total."""
    if not milestones:
        return

    amounts = [m.get("amount") for m in milestones]
    has_any_amount = any(a is not None for a in amounts)
    if not has_any_amount:
        return

    if any(a is None for a in amounts):
        raise ValidationDomainError(
            "If any milestone includes an amount, all milestones must specify an amount.",
            fields={
                "milestones": ["All milestones must specify an amount when pricing milestones."]
            },
        )

    milestone_sum = sum((Decimal(str(a)) for a in amounts), Decimal("0.00"))
    if milestone_sum != Decimal(str(total_amount)):
        raise ValidationDomainError(
            f"Milestone amounts ({milestone_sum}) must sum exactly to total_amount ({total_amount}).",
            fields={
                "milestones": [
                    f"Milestone amounts ({milestone_sum}) must equal total_amount ({total_amount})."
                ]
            },
        )


def create_proposal(
    *,
    engineer: User,
    service_request: ServiceRequest,
    title: str,
    scope: str,
    total_amount: Decimal,
    estimated_days: int,
    valid_until: date,
    currency: str | None = None,
    assumptions: str = "",
    exclusions: str = "",
    terms: str = "",
    deliverables: list[dict] | None = None,
    milestones: list[dict] | None = None,
) -> Proposal:
    """Create a Draft proposal with next incrementing version number."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can create proposals.")

    deliverables = deliverables or []
    milestones = milestones or []
    _validate_milestone_amounts(milestones, total_amount)

    resolved_currency = (currency or getattr(settings, "DEFAULT_CURRENCY", "USD")).upper()

    with transaction.atomic():
        locked_request = ServiceRequest.objects.select_for_update().get(pk=service_request.pk)
        if locked_request.status in {
            ServiceRequest.Status.WON,
            ServiceRequest.Status.CANCELLED,
            ServiceRequest.Status.CLOSED,
            ServiceRequest.Status.NOT_A_FIT,
        }:
            raise ConflictError(
                f"Cannot create a proposal for a request in '{locked_request.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        max_version = (
            Proposal.objects.filter(request=locked_request).aggregate(max_v=Max("version"))["max_v"]
            or 0
        )

        proposal = Proposal.objects.create(
            reference=generate_reference(ReferenceCounter.Prefix.PROPOSAL),
            request=locked_request,
            version=max_version + 1,
            title=title.strip(),
            scope=scope.strip(),
            assumptions=assumptions.strip(),
            exclusions=exclusions.strip(),
            total_amount=total_amount,
            currency=resolved_currency,
            estimated_days=estimated_days,
            terms=terms.strip(),
            valid_until=valid_until,
            status=Proposal.Status.DRAFT,
            created_by=engineer,
        )

        if deliverables:
            ProposalDeliverable.objects.bulk_create(
                [
                    ProposalDeliverable(
                        proposal=proposal,
                        title=d["title"].strip(),
                        description=d.get("description", "").strip(),
                        sort_order=d.get("sort_order", idx),
                    )
                    for idx, d in enumerate(deliverables)
                ]
            )

        if milestones:
            ProposalMilestone.objects.bulk_create(
                [
                    ProposalMilestone(
                        proposal=proposal,
                        title=m["title"].strip(),
                        description=m.get("description", "").strip(),
                        amount=m.get("amount"),
                        estimated_days=m.get("estimated_days"),
                        sort_order=m.get("sort_order", idx),
                    )
                    for idx, m in enumerate(milestones)
                ]
            )

        return proposal


def send_proposal(*, engineer: User, proposal: Proposal) -> Proposal:
    """Send a Draft proposal, superseding any existing Sent proposal on the same request."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can send proposals.")

    with transaction.atomic():
        locked_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
        locked_proposal = Proposal.objects.select_for_update().get(pk=proposal.pk)

        if locked_proposal.status != Proposal.Status.DRAFT:
            raise ConflictError(
                f"Only DRAFT proposals can be sent (current status: {locked_proposal.status}).",
                code="INVALID_STATE_TRANSITION",
            )

        if locked_request.status not in SENDABLE_REQUEST_STATUSES:
            raise ConflictError(
                f"Cannot send a proposal when request is in '{locked_request.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        # C-2: Only one SENT proposal per request at a time
        Proposal.objects.filter(
            request=locked_request,
            status=Proposal.Status.SENT,
        ).exclude(
            pk=locked_proposal.pk
        ).update(status=Proposal.Status.SUPERSEDED)

        locked_proposal.status = Proposal.Status.SENT
        locked_proposal.sent_at = timezone.now()
        locked_proposal.save(update_fields=["status", "sent_at", "updated_at"])

        if locked_request.status != ServiceRequest.Status.PROPOSAL_SENT:
            locked_request.status = ServiceRequest.Status.PROPOSAL_SENT
            locked_request.save(update_fields=["status", "updated_at"])

        if locked_request.client:
            enqueue_email(
                recipient_email=locked_request.client.email,
                subject=f"DevBridge: Proposal {locked_proposal.reference} is ready for review",
                body_text=(
                    f"A new proposal ({locked_proposal.reference}, v{locked_proposal.version}) "
                    f"for '{locked_request.title}' is ready for your review in the client portal."
                ),
                event_type="PROPOSAL_SENT",
            )

        return locked_proposal


def accept_proposal(
    *,
    client: User,
    proposal: Proposal,
    comments: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> tuple[Proposal, Project, bool]:
    """Atomically accept a Sent proposal and create exactly one Project (idempotent)."""
    if not client.is_client:
        raise ForbiddenError("Only the owning client can accept a proposal.")

    with transaction.atomic():
        locked_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
        locked_proposal = (
            Proposal.objects.select_for_update()
            .select_related("request", "request__client")
            .prefetch_related("milestones")
            .get(pk=proposal.pk)
        )

        if locked_request.client_id != client.id:
            raise ForbiddenError("You do not have permission to respond to this proposal.")

        # Idempotent retry / concurrent acceptance guard
        if locked_proposal.status == Proposal.Status.ACCEPTED:
            existing_project = Project.objects.filter(request=locked_request).first()
            if existing_project is not None:
                return locked_proposal, existing_project, False

        if locked_proposal.status != Proposal.Status.SENT:
            raise ConflictError(
                f"Cannot accept a proposal in '{locked_proposal.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        if locked_proposal.valid_until < timezone.localdate():
            raise ConflictError(
                "This proposal has passed its validity date and can no longer be accepted.",
                code="PROPOSAL_EXPIRED",
            )

        locked_proposal.status = Proposal.Status.ACCEPTED
        locked_proposal.save(update_fields=["status", "updated_at"])

        locked_request.status = ServiceRequest.Status.WON
        locked_request.save(update_fields=["status", "updated_at"])

        ProposalResponse.objects.create(
            proposal=locked_proposal,
            client=client,
            response=ProposalResponse.ResponseChoice.ACCEPTED,
            comments=comments.strip(),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512],
        )

        project = create_project_from_proposal(locked_proposal)

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            enqueue_email(
                recipient_email=engineer.email,
                subject=f"Proposal {locked_proposal.reference} accepted — Project {project.reference} created",
                body_text=(
                    f"{client.email} accepted proposal {locked_proposal.reference}. "
                    f"Project {project.reference} has been created."
                ),
                event_type="PROPOSAL_ACCEPTED",
            )

        enqueue_email(
            recipient_email=client.email,
            subject=f"DevBridge: Project {project.reference} is now set up",
            body_text=(
                f"Thank you for accepting proposal {locked_proposal.reference}. "
                f"Your project {project.reference} ('{project.title}') is now in kick-off."
            ),
            event_type="PROJECT_CREATED",
        )

        return locked_proposal, project, True


def decline_proposal(
    *,
    client: User,
    proposal: Proposal,
    comments: str = "",
    ip_address: str | None = None,
    user_agent: str = "",
) -> Proposal:
    """Decline a Sent proposal and record an append-only ProposalResponse."""
    if not client.is_client:
        raise ForbiddenError("Only the owning client can decline a proposal.")

    with transaction.atomic():
        locked_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
        locked_proposal = Proposal.objects.select_for_update().get(pk=proposal.pk)

        if locked_request.client_id != client.id:
            raise ForbiddenError("You do not have permission to respond to this proposal.")

        if locked_proposal.status != Proposal.Status.SENT:
            raise ConflictError(
                f"Cannot decline a proposal in '{locked_proposal.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        locked_proposal.status = Proposal.Status.DECLINED
        locked_proposal.save(update_fields=["status", "updated_at"])

        ProposalResponse.objects.create(
            proposal=locked_proposal,
            client=client,
            response=ProposalResponse.ResponseChoice.DECLINED,
            comments=comments.strip(),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512],
        )

        has_other_sent = Proposal.objects.filter(
            request=locked_request,
            status=Proposal.Status.SENT,
        ).exists()
        if not has_other_sent:
            locked_request.status = ServiceRequest.Status.LOST
            locked_request.save(update_fields=["status", "updated_at"])

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            enqueue_email(
                recipient_email=engineer.email,
                subject=f"Proposal {locked_proposal.reference} declined",
                body_text=(
                    f"{client.email} declined proposal {locked_proposal.reference}. "
                    f"Comments: {comments.strip() or 'None provided.'}"
                ),
                event_type="PROPOSAL_DECLINED",
            )

        return locked_proposal
