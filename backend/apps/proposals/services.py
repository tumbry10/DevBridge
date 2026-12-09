"""Proposal domain services including full lifecycle, audit, expiry, and Project conversion."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.accounts.models import User
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ConflictError, ForbiddenError, ValidationDomainError
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.engagements.models import ServiceRequest
from apps.engagements.services import transition_request
from apps.notifications.services import dispatch_notification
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
    ip_address: str | None = None,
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

        record_audit_log(
            actor=engineer,
            action="PROPOSAL_CREATED",
            object_type="Proposal",
            object_id=proposal.public_id,
            description=f"Draft proposal {proposal.reference} (v{proposal.version}) created.",
            metadata={"reference": proposal.reference, "version": proposal.version},
            ip_address=ip_address,
        )
        return proposal


def update_draft_proposal(
    *,
    engineer: User,
    proposal: Proposal,
    data: dict,
    ip_address: str | None = None,
) -> Proposal:
    """Update a Draft proposal; Sent/terminal proposals are immutable (409)."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can edit proposals.")

    with transaction.atomic():
        locked = Proposal.objects.select_for_update().get(pk=proposal.pk)
        if locked.status != Proposal.Status.DRAFT:
            raise ConflictError(
                f"Only DRAFT proposals can be edited (current status: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )

        new_total = data.get("total_amount", locked.total_amount)
        if "milestones" in data:
            _validate_milestone_amounts(data["milestones"], new_total)
        elif "total_amount" in data:
            existing_ms = [{"amount": m.amount} for m in locked.milestones.all()]
            _validate_milestone_amounts(existing_ms, new_total)

        editable_fields = (
            "title",
            "scope",
            "assumptions",
            "exclusions",
            "total_amount",
            "currency",
            "estimated_days",
            "terms",
            "valid_until",
        )
        update_fields = ["updated_at"]
        for field in editable_fields:
            if field in data:
                val = data[field]
                if isinstance(val, str):
                    val = val.strip()
                    if field == "currency":
                        val = val.upper()
                setattr(locked, field, val)
                update_fields.append(field)
        locked.save(update_fields=update_fields)

        if "deliverables" in data:
            locked.deliverables.all().delete()
            ProposalDeliverable.objects.bulk_create(
                [
                    ProposalDeliverable(
                        proposal=locked,
                        title=d["title"].strip(),
                        description=d.get("description", "").strip(),
                        sort_order=d.get("sort_order", idx),
                    )
                    for idx, d in enumerate(data["deliverables"])
                ]
            )

        if "milestones" in data:
            locked.milestones.all().delete()
            ProposalMilestone.objects.bulk_create(
                [
                    ProposalMilestone(
                        proposal=locked,
                        title=m["title"].strip(),
                        description=m.get("description", "").strip(),
                        amount=m.get("amount"),
                        estimated_days=m.get("estimated_days"),
                        sort_order=m.get("sort_order", idx),
                    )
                    for idx, m in enumerate(data["milestones"])
                ]
            )

        record_audit_log(
            actor=engineer,
            action="PROPOSAL_DRAFT_UPDATED",
            object_type="Proposal",
            object_id=locked.public_id,
            description=f"Draft proposal {locked.reference} updated.",
            ip_address=ip_address,
        )
        return locked


def delete_draft_proposal(
    *,
    engineer: User,
    proposal: Proposal,
    ip_address: str | None = None,
) -> None:
    """Hard-delete a proposal ONLY while in DRAFT status."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can delete draft proposals.")

    with transaction.atomic():
        locked = Proposal.objects.select_for_update().get(pk=proposal.pk)
        if locked.status != Proposal.Status.DRAFT:
            raise ConflictError(
                f"Cannot delete proposal in '{locked.status}' status. Only DRAFT proposals may be deleted.",
                code="INVALID_STATE_TRANSITION",
            )
        ref = locked.reference
        pub_id = locked.public_id
        locked.delete()
        record_audit_log(
            actor=engineer,
            action="PROPOSAL_DRAFT_DELETED",
            object_type="Proposal",
            object_id=pub_id,
            description=f"Draft proposal {ref} deleted.",
            ip_address=ip_address,
        )


def send_proposal(
    *,
    engineer: User,
    proposal: Proposal,
    ip_address: str | None = None,
) -> Proposal:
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
        superseded_ids = list(
            Proposal.objects.filter(
                request=locked_request,
                status=Proposal.Status.SENT,
            )
            .exclude(pk=locked_proposal.pk)
            .values_list("public_id", flat=True)
        )
        if superseded_ids:
            Proposal.objects.filter(public_id__in=superseded_ids).update(
                status=Proposal.Status.SUPERSEDED
            )

        locked_proposal.status = Proposal.Status.SENT
        locked_proposal.sent_at = timezone.now()
        locked_proposal.save(update_fields=["status", "sent_at", "updated_at"])

        if locked_request.status != ServiceRequest.Status.PROPOSAL_SENT:
            transition_request(
                service_request=locked_request,
                target_status=ServiceRequest.Status.PROPOSAL_SENT,
                actor=engineer,
                note=f"Proposal {locked_proposal.reference} (v{locked_proposal.version}) sent.",
                allow_system=True,
                ip_address=ip_address,
            )

        record_audit_log(
            actor=engineer,
            action="PROPOSAL_SENT",
            object_type="Proposal",
            object_id=locked_proposal.public_id,
            description=f"Proposal {locked_proposal.reference} (v{locked_proposal.version}) sent.",
            metadata={"superseded": [str(uid) for uid in superseded_ids]},
            ip_address=ip_address,
        )

        if locked_request.client:
            dispatch_notification(
                recipient=locked_request.client,
                event_type="PROPOSAL_SENT",
                title=f"Proposal {locked_proposal.reference} is ready for review",
                message=(
                    f"A new proposal ({locked_proposal.reference}, v{locked_proposal.version}) "
                    f"for '{locked_request.title}' is ready for your review in the client portal."
                ),
                deep_link=f"/portal/proposals/{locked_proposal.public_id}",
                email_subject=f"DevBridge: Proposal {locked_proposal.reference} is ready for review",
            )

        return locked_proposal


def withdraw_proposal(
    *,
    engineer: User,
    proposal: Proposal,
    note: str = "",
    ip_address: str | None = None,
) -> Proposal:
    """Withdraw a Sent proposal (SENT -> WITHDRAWN)."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can withdraw proposals.")

    with transaction.atomic():
        locked = (
            Proposal.objects.select_for_update()
            .select_related("request", "request__client")
            .get(pk=proposal.pk)
        )
        if locked.status != Proposal.Status.SENT:
            raise ConflictError(
                f"Only SENT proposals can be withdrawn (current status: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )
        locked.status = Proposal.Status.WITHDRAWN
        locked.save(update_fields=["status", "updated_at"])

        record_audit_log(
            actor=engineer,
            action="PROPOSAL_WITHDRAWN",
            object_type="Proposal",
            object_id=locked.public_id,
            description=f"Proposal {locked.reference} withdrawn.",
            metadata={"note": note.strip()},
            ip_address=ip_address,
        )
        return locked


def extend_proposal_validity(
    *,
    engineer: User,
    proposal: Proposal,
    new_valid_until: date,
    note: str = "",
    ip_address: str | None = None,
) -> Proposal:
    """Extend valid_until on a SENT or EXPIRED proposal (reviving EXPIRED -> SENT)."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can extend proposal validity.")

    if new_valid_until < timezone.localdate():
        raise ValidationDomainError(
            "New validity date must be today or in the future.",
            fields={"valid_until": ["Must be today or a future date."]},
        )

    with transaction.atomic():
        locked_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
        locked = Proposal.objects.select_for_update().get(pk=proposal.pk)

        if locked.status not in {Proposal.Status.SENT, Proposal.Status.EXPIRED}:
            raise ConflictError(
                f"Cannot extend validity for a proposal in '{locked.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        previous_valid_until = locked.valid_until
        previous_status = locked.status
        locked.valid_until = new_valid_until
        locked.status = Proposal.Status.SENT
        locked.save(update_fields=["valid_until", "status", "updated_at"])

        if (
            previous_status == Proposal.Status.EXPIRED
            and locked_request.status == ServiceRequest.Status.LOST
        ):
            transition_request(
                service_request=locked_request,
                target_status=ServiceRequest.Status.IN_REVIEW,
                actor=engineer,
                note=f"Reopened via proposal {locked.reference} validity extension.",
                allow_system=True,
                ip_address=ip_address,
            )
            transition_request(
                service_request=locked_request,
                target_status=ServiceRequest.Status.PROPOSAL_SENT,
                actor=engineer,
                note=f"Proposal {locked.reference} extended until {new_valid_until}.",
                allow_system=True,
                ip_address=ip_address,
            )

        record_audit_log(
            actor=engineer,
            action="PROPOSAL_EXTENDED",
            object_type="Proposal",
            object_id=locked.public_id,
            description=f"Proposal {locked.reference} extended to {new_valid_until}.",
            metadata={
                "previous_valid_until": previous_valid_until.isoformat(),
                "new_valid_until": new_valid_until.isoformat(),
                "note": note.strip(),
            },
            ip_address=ip_address,
        )
        return locked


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

        transition_request(
            service_request=locked_request,
            target_status=ServiceRequest.Status.WON,
            actor=client,
            note=f"Proposal {locked_proposal.reference} accepted by client.",
            allow_system=True,
            ip_address=ip_address,
        )

        ProposalResponse.objects.create(
            proposal=locked_proposal,
            client=client,
            response=ProposalResponse.ResponseChoice.ACCEPTED,
            comments=comments.strip(),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512],
        )

        project = create_project_from_proposal(locked_proposal)

        record_audit_log(
            actor=client,
            action="PROPOSAL_ACCEPTED",
            object_type="Proposal",
            object_id=locked_proposal.public_id,
            description=f"Proposal {locked_proposal.reference} accepted; Project {project.reference} created.",
            metadata={
                "project_public_id": str(project.public_id),
                "project_reference": project.reference,
            },
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="PROPOSAL_ACCEPTED",
                title=f"Proposal {locked_proposal.reference} accepted",
                message=(
                    f"{client.email} accepted proposal {locked_proposal.reference}. "
                    f"Project {project.reference} has been created."
                ),
                deep_link=f"/workspace/projects/{project.public_id}",
                email_subject=f"Proposal {locked_proposal.reference} accepted — Project {project.reference} created",
            )

        dispatch_notification(
            recipient=client,
            event_type="PROJECT_CREATED",
            title=f"Project {project.reference} is now set up",
            message=(
                f"Thank you for accepting proposal {locked_proposal.reference}. "
                f"Your project {project.reference} ('{project.title}') is now in kick-off."
            ),
            deep_link=f"/portal/projects/{project.public_id}",
            email_subject=f"DevBridge: Project {project.reference} is now set up",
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
        if not has_other_sent and locked_request.status == ServiceRequest.Status.PROPOSAL_SENT:
            transition_request(
                service_request=locked_request,
                target_status=ServiceRequest.Status.LOST,
                actor=client,
                note=f"Proposal {locked_proposal.reference} declined by client.",
                allow_system=True,
                ip_address=ip_address,
            )

        record_audit_log(
            actor=client,
            action="PROPOSAL_DECLINED",
            object_type="Proposal",
            object_id=locked_proposal.public_id,
            description=f"Proposal {locked_proposal.reference} declined.",
            metadata={"comments": comments.strip()},
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="PROPOSAL_DECLINED",
                title=f"Proposal {locked_proposal.reference} declined",
                message=(
                    f"{client.email} declined proposal {locked_proposal.reference}. "
                    f"Comments: {comments.strip() or 'None provided.'}"
                ),
                deep_link=f"/workspace/requests/{locked_request.public_id}",
            )

        return locked_proposal


def expire_overdue_proposals() -> dict[str, int]:
    """Daily worker: mark overdue SENT proposals EXPIRED and move requests to LOST."""
    today = timezone.localdate()
    overdue_ids = list(
        Proposal.objects.filter(
            status=Proposal.Status.SENT,
            valid_until__lt=today,
        ).values_list("pk", flat=True)
    )

    expired_count = 0
    requests_lost = 0
    engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()

    for proposal_pk in overdue_ids:
        with transaction.atomic():
            proposal = (
                Proposal.objects.select_for_update()
                .select_related("request", "request__client")
                .filter(pk=proposal_pk, status=Proposal.Status.SENT, valid_until__lt=today)
                .first()
            )
            if proposal is None:
                continue

            locked_request = ServiceRequest.objects.select_for_update().get(pk=proposal.request_id)
            proposal.status = Proposal.Status.EXPIRED
            proposal.save(update_fields=["status", "updated_at"])
            expired_count += 1

            record_audit_log(
                actor=None,
                action="PROPOSAL_EXPIRED",
                object_type="Proposal",
                object_id=proposal.public_id,
                description=f"Proposal {proposal.reference} expired (valid_until={proposal.valid_until}).",
            )

            has_other_sent = Proposal.objects.filter(
                request=locked_request,
                status=Proposal.Status.SENT,
            ).exists()
            if not has_other_sent and locked_request.status == ServiceRequest.Status.PROPOSAL_SENT:
                transition_request(
                    service_request=locked_request,
                    target_status=ServiceRequest.Status.LOST,
                    actor=None,
                    note=f"Proposal {proposal.reference} expired without response.",
                    allow_system=True,
                )
                requests_lost += 1

            if locked_request.client:
                dispatch_notification(
                    recipient=locked_request.client,
                    event_type="PROPOSAL_EXPIRED",
                    title=f"Proposal {proposal.reference} has expired",
                    message=f"Proposal {proposal.reference} expired on {proposal.valid_until}.",
                    deep_link=f"/portal/proposals/{proposal.public_id}",
                )
            if engineer:
                dispatch_notification(
                    recipient=engineer,
                    event_type="PROPOSAL_EXPIRED",
                    title=f"Proposal {proposal.reference} expired",
                    message=f"Proposal {proposal.reference} for {locked_request.reference} expired.",
                    deep_link=f"/workspace/requests/{locked_request.public_id}",
                )

    return {"expired": expired_count, "requests_lost": requests_lost}
