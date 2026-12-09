"""Project, milestone, task, update, and change-request state machines & services."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ConflictError, ForbiddenError, ValidationDomainError
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.engagements.models import ServiceRequest
from apps.engagements.services import transition_request
from apps.notifications.services import dispatch_notification
from apps.projects.models import (
    ChangeRequest,
    MilestoneApproval,
    Project,
    ProjectActivity,
    ProjectMilestone,
    ProjectUpdate,
    Task,
    Visibility,
)

PS = Project.Status
MS = ProjectMilestone.Status
TS = Task.Status
CS = ChangeRequest.Status

PROJECT_TRANSITIONS: dict[str, dict[str, set[str]]] = {
    PS.PLANNING: {PS.IN_PROGRESS: {"ENGINEER"}, PS.CANCELLED: {"ENGINEER"}},
    PS.IN_PROGRESS: {
        PS.AWAITING_CLIENT: {"ENGINEER"},
        PS.ON_HOLD: {"ENGINEER"},
        PS.IN_REVIEW: {"ENGINEER"},
        PS.DELIVERED: {"ENGINEER"},
        PS.CANCELLED: {"ENGINEER"},
    },
    PS.AWAITING_CLIENT: {
        PS.IN_PROGRESS: {"ENGINEER"},
        PS.ON_HOLD: {"ENGINEER"},
        PS.CANCELLED: {"ENGINEER"},
    },
    PS.ON_HOLD: {PS.IN_PROGRESS: {"ENGINEER"}, PS.CANCELLED: {"ENGINEER"}},
    PS.IN_REVIEW: {
        PS.REVISION: {"CLIENT", "ENGINEER"},
        PS.IN_PROGRESS: {"ENGINEER"},
        PS.DELIVERED: {"ENGINEER"},
    },
    PS.REVISION: {PS.IN_PROGRESS: {"ENGINEER"}, PS.IN_REVIEW: {"ENGINEER"}},
    PS.DELIVERED: {
        PS.COMPLETED: {"CLIENT", "ENGINEER"},
        PS.REVISION: {"CLIENT", "ENGINEER"},
    },
    PS.COMPLETED: {},
    PS.CANCELLED: {},
}

TASK_TRANSITIONS: dict[str, set[str]] = {
    TS.TO_DO: {TS.IN_PROGRESS, TS.BLOCKED, TS.DONE},
    TS.IN_PROGRESS: {TS.TO_DO, TS.BLOCKED, TS.DONE},
    TS.BLOCKED: {TS.TO_DO, TS.IN_PROGRESS, TS.DONE},
    TS.DONE: {TS.IN_PROGRESS},
}


def _record_activity(
    project: Project,
    *,
    actor: User | None,
    activity_type: str,
    description: str,
    visibility: str = Visibility.CLIENT,
) -> ProjectActivity:
    return ProjectActivity.objects.create(
        project=project,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        activity_type=activity_type,
        description=description,
        visibility=visibility,
    )


def create_project_from_proposal(proposal) -> Project:
    """Create a Project and copy ProposalMilestones inside an existing atomic lock."""
    today = timezone.localdate()
    due_date = today + timedelta(days=proposal.estimated_days) if proposal.estimated_days else None

    project = Project.objects.create(
        reference=generate_reference(ReferenceCounter.Prefix.PROJECT),
        request=proposal.request,
        accepted_proposal=proposal,
        client=proposal.request.client,
        title=proposal.title,
        description=proposal.scope,
        status=Project.Status.PLANNING,
        start_date=today,
        due_date=due_date,
    )

    proposal_milestones = list(proposal.milestones.all().order_by("sort_order", "id"))
    if proposal_milestones:
        ProjectMilestone.objects.bulk_create(
            [
                ProjectMilestone(
                    project=project,
                    title=pm.title,
                    description=pm.description,
                    amount=pm.amount,
                    status=ProjectMilestone.Status.NOT_STARTED,
                    sort_order=pm.sort_order,
                )
                for pm in proposal_milestones
            ]
        )

    _record_activity(
        project,
        actor=proposal.request.client,
        activity_type="PROJECT_CREATED",
        description=f"Project {project.reference} created from proposal {proposal.reference}.",
    )
    return project


def transition_project(
    *,
    project: Project,
    target_status: str,
    actor: User,
    note: str = "",
    ip_address: str | None = None,
) -> Project:
    """Validate and execute a Project state transition with milestone & override guards."""
    with transaction.atomic():
        locked = (
            Project.objects.select_for_update()
            .select_related("request", "client")
            .prefetch_related("milestones")
            .get(pk=project.pk)
        )
        previous_status = locked.status
        if previous_status == target_status:
            return locked

        allowed_targets = PROJECT_TRANSITIONS.get(previous_status, {})
        if target_status not in allowed_targets:
            raise ConflictError(
                f"Cannot transition project from {previous_status} to {target_status}.",
                code="INVALID_STATE_TRANSITION",
            )

        allowed_actors = allowed_targets[target_status]
        is_owner_client = actor.is_client and locked.client_id == actor.id
        permitted = (actor.is_engineer and "ENGINEER" in allowed_actors) or (
            is_owner_client and "CLIENT" in allowed_actors
        )
        if not permitted:
            raise ForbiddenError(
                f"You are not permitted to move project from {previous_status} to {target_status}."
            )

        if target_status == PS.DELIVERED:
            unapproved = locked.milestones.exclude(status=MS.APPROVED).exists()
            if unapproved:
                raise ConflictError(
                    "All project milestones must be APPROVED before moving to DELIVERED.",
                    code="MILESTONES_NOT_APPROVED",
                )

        is_override = False
        if target_status == PS.COMPLETED and actor.is_engineer:
            if not note.strip():
                raise ValidationDomainError(
                    "An override note is required when the engineer marks a project COMPLETED.",
                    fields={"note": ["A non-empty override note is required."]},
                )
            is_override = True

        locked.status = target_status
        update_fields = ["status", "updated_at"]
        if target_status == PS.COMPLETED:
            locked.completed_at = timezone.now()
            update_fields.append("completed_at")
        locked.save(update_fields=update_fields)

        _record_activity(
            locked,
            actor=actor,
            activity_type="PROJECT_STATUS_CHANGED",
            description=f"Project status changed from {previous_status} to {target_status}.",
        )

        record_audit_log(
            actor=actor,
            action="PROJECT_COMPLETED_OVERRIDE" if is_override else "PROJECT_STATUS_CHANGED",
            object_type="Project",
            object_id=locked.public_id,
            description=f"{locked.reference}: {previous_status} -> {target_status}",
            metadata={
                "previous_status": previous_status,
                "new_status": target_status,
                "is_engineer_override": is_override,
                "note": note.strip(),
            },
            ip_address=ip_address,
        )

        # Auto-close originating ServiceRequest (WON -> CLOSED) per C-4
        if target_status in {PS.COMPLETED, PS.CANCELLED}:
            if locked.request.status == ServiceRequest.Status.WON:
                transition_request(
                    service_request=locked.request,
                    target_status=ServiceRequest.Status.CLOSED,
                    actor=actor,
                    note=f"Auto-closed because project {locked.reference} reached {target_status}.",
                    allow_system=True,
                    ip_address=ip_address,
                )

        if target_status == PS.DELIVERED:
            dispatch_notification(
                recipient=locked.client,
                event_type="PROJECT_DELIVERED",
                title=f"Project {locked.reference} is ready for final sign-off",
                message=f"All milestones for {locked.title} are complete. Please sign off delivery.",
                deep_link=f"/portal/projects/{locked.public_id}",
            )
        elif target_status == PS.COMPLETED:
            engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
            counterparty = engineer if actor.is_client else locked.client
            if counterparty:
                dispatch_notification(
                    recipient=counterparty,
                    event_type="PROJECT_COMPLETED",
                    title=f"Project {locked.reference} completed",
                    message=f"Project {locked.reference} ('{locked.title}') has been marked completed.",
                    deep_link=(
                        f"/workspace/projects/{locked.public_id}"
                        if counterparty.is_engineer
                        else f"/portal/projects/{locked.public_id}"
                    ),
                )

        return locked


def start_milestone(
    *, engineer: User, milestone: ProjectMilestone, ip_address: str | None = None
) -> ProjectMilestone:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can start milestones.")

    with transaction.atomic():
        locked = (
            ProjectMilestone.objects.select_for_update()
            .select_related("project")
            .get(pk=milestone.pk)
        )
        if locked.status not in {MS.NOT_STARTED, MS.CHANGES_REQUESTED}:
            raise ConflictError(
                f"Cannot start milestone from '{locked.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )
        prev = locked.status
        locked.status = MS.IN_PROGRESS
        locked.save(update_fields=["status"])
        _record_activity(
            locked.project,
            actor=engineer,
            activity_type="MILESTONE_STARTED",
            description=f"Milestone '{locked.title}' moved to IN_PROGRESS.",
        )
        record_audit_log(
            actor=engineer,
            action="MILESTONE_STARTED",
            object_type="ProjectMilestone",
            object_id=locked.public_id,
            description=f"{locked.project.reference} · {locked.title}: {prev} -> IN_PROGRESS",
            ip_address=ip_address,
        )
        return locked


def submit_milestone(
    *,
    engineer: User,
    milestone: ProjectMilestone,
    ip_address: str | None = None,
) -> ProjectMilestone:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can submit milestones for review.")

    with transaction.atomic():
        locked = (
            ProjectMilestone.objects.select_for_update()
            .select_related("project", "project__client")
            .get(pk=milestone.pk)
        )
        if locked.status not in {MS.IN_PROGRESS, MS.CHANGES_REQUESTED}:
            raise ConflictError(
                f"Cannot submit milestone for review from '{locked.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )
        locked.status = MS.SUBMITTED_FOR_REVIEW
        locked.submitted_at = timezone.now()
        locked.save(update_fields=["status", "submitted_at"])

        _record_activity(
            locked.project,
            actor=engineer,
            activity_type="MILESTONE_SUBMITTED",
            description=f"Milestone '{locked.title}' submitted for client review.",
        )
        record_audit_log(
            actor=engineer,
            action="MILESTONE_SUBMITTED",
            object_type="ProjectMilestone",
            object_id=locked.public_id,
            description=f"Milestone '{locked.title}' submitted for review.",
            ip_address=ip_address,
        )
        dispatch_notification(
            recipient=locked.project.client,
            event_type="MILESTONE_SUBMITTED",
            title=f"Milestone ready for review: {locked.title}",
            message=f"Milestone '{locked.title}' on {locked.project.reference} is ready for your approval.",
            deep_link=f"/portal/projects/{locked.project.public_id}",
        )
        return locked


def approve_milestone(
    *,
    actor: User,
    milestone: ProjectMilestone,
    comment: str = "",
    ip_address: str | None = None,
) -> ProjectMilestone:
    """Approve a submitted milestone (Client or audited Engineer override with required comment)."""
    with transaction.atomic():
        locked = (
            ProjectMilestone.objects.select_for_update()
            .select_related("project", "project__client")
            .get(pk=milestone.pk)
        )
        if locked.status != MS.SUBMITTED_FOR_REVIEW:
            raise ConflictError(
                f"Only SUBMITTED_FOR_REVIEW milestones can be approved (current: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )

        is_override = False
        if actor.is_engineer:
            if not comment.strip():
                raise ValidationDomainError(
                    "An override note is required when the engineer approves a milestone.",
                    fields={"comment": ["A non-empty override note is required."]},
                )
            is_override = True
        elif not (actor.is_client and locked.project.client_id == actor.id):
            raise ForbiddenError("You do not have permission to approve this milestone.")

        locked.status = MS.APPROVED
        locked.approved_at = timezone.now()
        locked.save(update_fields=["status", "approved_at"])

        MilestoneApproval.objects.create(
            milestone=locked,
            actor=actor,
            decision=MilestoneApproval.Decision.APPROVED,
            is_engineer_override=is_override,
            comment=comment.strip(),
        )
        _record_activity(
            locked.project,
            actor=actor,
            activity_type="MILESTONE_APPROVED",
            description=f"Milestone '{locked.title}' approved.",
        )
        record_audit_log(
            actor=actor,
            action="MILESTONE_APPROVED_OVERRIDE" if is_override else "MILESTONE_APPROVED",
            object_type="ProjectMilestone",
            object_id=locked.public_id,
            description=f"Milestone '{locked.title}' approved.",
            metadata={"is_engineer_override": is_override, "comment": comment.strip()},
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if actor.is_client and engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="MILESTONE_APPROVED",
                title=f"Milestone approved: {locked.title}",
                message=f"Client approved milestone '{locked.title}' on {locked.project.reference}.",
                deep_link=f"/workspace/projects/{locked.project.public_id}",
            )
        return locked


def request_milestone_changes(
    *,
    client: User,
    milestone: ProjectMilestone,
    comment: str,
    ip_address: str | None = None,
) -> ProjectMilestone:
    """Client requests changes on a submitted milestone."""
    if not comment.strip():
        raise ValidationDomainError(
            "Please explain what changes are needed.",
            fields={"comment": ["A comment explaining the requested changes is required."]},
        )

    with transaction.atomic():
        locked = (
            ProjectMilestone.objects.select_for_update()
            .select_related("project", "project__client")
            .get(pk=milestone.pk)
        )
        if not (client.is_client and locked.project.client_id == client.id):
            raise ForbiddenError("Only the owning client can request milestone changes.")

        if locked.status != MS.SUBMITTED_FOR_REVIEW:
            raise ConflictError(
                f"Cannot request changes on a milestone in '{locked.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )

        locked.status = MS.CHANGES_REQUESTED
        locked.save(update_fields=["status"])

        MilestoneApproval.objects.create(
            milestone=locked,
            actor=client,
            decision=MilestoneApproval.Decision.CHANGES_REQUESTED,
            is_engineer_override=False,
            comment=comment.strip(),
        )

        if locked.project.status == PS.IN_REVIEW:
            locked.project.status = PS.REVISION
            locked.project.save(update_fields=["status", "updated_at"])

        _record_activity(
            locked.project,
            actor=client,
            activity_type="MILESTONE_CHANGES_REQUESTED",
            description=f"Changes requested on milestone '{locked.title}'.",
        )
        record_audit_log(
            actor=client,
            action="MILESTONE_CHANGES_REQUESTED",
            object_type="ProjectMilestone",
            object_id=locked.public_id,
            description=f"Changes requested on milestone '{locked.title}'.",
            metadata={"comment": comment.strip()},
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="MILESTONE_CHANGES_REQUESTED",
                title=f"Changes requested: {locked.title}",
                message=f"Client requested changes on '{locked.title}': {comment.strip()}",
                deep_link=f"/workspace/projects/{locked.project.public_id}",
            )
        return locked


def create_task(
    *,
    engineer: User,
    project: Project,
    title: str,
    description: str = "",
    milestone: ProjectMilestone | None = None,
    priority: str = Task.Priority.MEDIUM,
    visibility: str = Visibility.INTERNAL,
    due_date: date | None = None,
) -> Task:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can create project tasks.")
    if milestone and milestone.project_id != project.id:
        raise ValidationDomainError("Milestone does not belong to this project.")

    task = Task.objects.create(
        project=project,
        milestone=milestone,
        title=title.strip(),
        description=description.strip(),
        priority=priority,
        visibility=visibility,
        due_date=due_date,
    )
    _record_activity(
        project,
        actor=engineer,
        activity_type="TASK_CREATED",
        description=f"Task '{task.title}' created.",
        visibility=visibility,
    )
    return task


def update_task(*, engineer: User, task: Task, data: dict) -> Task:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can update tasks.")

    with transaction.atomic():
        locked = Task.objects.select_for_update().get(pk=task.pk)
        new_status = data.get("status")
        if new_status and new_status != locked.status:
            if new_status not in TASK_TRANSITIONS.get(locked.status, set()):
                raise ConflictError(
                    f"Cannot transition task from {locked.status} to {new_status}.",
                    code="INVALID_STATE_TRANSITION",
                )
            locked.status = new_status
            locked.completed_at = timezone.now() if new_status == TS.DONE else None

        for field in ("title", "description", "priority", "visibility", "due_date"):
            if field in data:
                val = data[field]
                setattr(locked, field, val.strip() if isinstance(val, str) else val)

        locked.save()
        return locked


def create_project_update(
    *,
    engineer: User,
    project: Project,
    title: str,
    body: str,
    visibility: str = Visibility.CLIENT,
) -> ProjectUpdate:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can post project updates.")

    update = ProjectUpdate.objects.create(
        project=project,
        author=engineer,
        title=title.strip(),
        body=body.strip(),
        visibility=visibility,
    )
    _record_activity(
        project,
        actor=engineer,
        activity_type="PROJECT_UPDATE_POSTED",
        description=f"Update posted: {update.title}",
        visibility=visibility,
    )
    return update


def create_change_request(
    *,
    engineer: User,
    project: Project,
    title: str,
    description: str,
    amount_delta: Decimal = Decimal("0.00"),
    currency: str | None = None,
    days_delta: int = 0,
    milestone_changes: list[dict] | None = None,
    ip_address: str | None = None,
) -> ChangeRequest:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can create change requests.")

    with transaction.atomic():
        cr = ChangeRequest.objects.create(
            reference=generate_reference(ReferenceCounter.Prefix.CHANGE_REQUEST),
            project=project,
            title=title.strip(),
            description=description.strip(),
            amount_delta=amount_delta,
            currency=(currency or getattr(settings, "DEFAULT_CURRENCY", "USD")).upper(),
            days_delta=days_delta,
            milestone_changes=milestone_changes or [],
            status=CS.DRAFT,
            requested_by=engineer,
        )
        record_audit_log(
            actor=engineer,
            action="CHANGE_REQUEST_CREATED",
            object_type="ChangeRequest",
            object_id=cr.public_id,
            description=f"Change request {cr.reference} created.",
            ip_address=ip_address,
        )
        return cr


def send_change_request(
    *,
    engineer: User,
    change_request: ChangeRequest,
    ip_address: str | None = None,
) -> ChangeRequest:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can send change requests.")

    with transaction.atomic():
        locked = (
            ChangeRequest.objects.select_for_update()
            .select_related("project", "project__client")
            .get(pk=change_request.pk)
        )
        if locked.status != CS.DRAFT:
            raise ConflictError(
                f"Only DRAFT change requests can be sent (current: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )
        locked.status = CS.SENT
        locked.save(update_fields=["status", "updated_at"])
        record_audit_log(
            actor=engineer,
            action="CHANGE_REQUEST_SENT",
            object_type="ChangeRequest",
            object_id=locked.public_id,
            description=f"Change request {locked.reference} sent to client.",
            ip_address=ip_address,
        )
        dispatch_notification(
            recipient=locked.project.client,
            event_type="CHANGE_REQUEST_SENT",
            title=f"Change request {locked.reference}: {locked.title}",
            message=f"A scope/schedule change request ({locked.reference}) is ready for your review.",
            deep_link=f"/portal/projects/{locked.project.public_id}",
        )
        return locked


def accept_change_request(
    *,
    client: User,
    change_request: ChangeRequest,
    ip_address: str | None = None,
) -> ChangeRequest:
    with transaction.atomic():
        locked = (
            ChangeRequest.objects.select_for_update()
            .select_related("project", "project__client")
            .get(pk=change_request.pk)
        )
        if not (client.is_client and locked.project.client_id == client.id):
            raise ForbiddenError("Only the owning client can accept this change request.")
        if locked.status != CS.SENT:
            raise ConflictError(
                f"Only SENT change requests can be accepted (current: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )

        locked.status = CS.ACCEPTED
        locked.responded_by = client
        locked.responded_at = timezone.now()
        locked.save(update_fields=["status", "responded_by", "responded_at", "updated_at"])

        # Apply milestone additions & project due_date delta
        project = locked.project
        if locked.days_delta and project.due_date:
            project.due_date = project.due_date + timedelta(days=locked.days_delta)
            project.save(update_fields=["due_date", "updated_at"])

        next_order = project.milestones.count()
        for idx, item in enumerate(locked.milestone_changes or []):
            if isinstance(item, dict) and item.get("title"):
                ProjectMilestone.objects.create(
                    project=project,
                    title=str(item["title"]).strip(),
                    description=str(item.get("description", "")).strip(),
                    amount=Decimal(str(item["amount"])) if item.get("amount") is not None else None,
                    status=MS.NOT_STARTED,
                    sort_order=next_order + idx,
                )

        _record_activity(
            project,
            actor=client,
            activity_type="CHANGE_REQUEST_ACCEPTED",
            description=f"Change request {locked.reference} ('{locked.title}') accepted.",
        )
        record_audit_log(
            actor=client,
            action="CHANGE_REQUEST_ACCEPTED",
            object_type="ChangeRequest",
            object_id=locked.public_id,
            description=f"Change request {locked.reference} accepted.",
            metadata={"amount_delta": str(locked.amount_delta), "days_delta": locked.days_delta},
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="CHANGE_REQUEST_ACCEPTED",
                title=f"Change request {locked.reference} accepted",
                message=f"Client accepted {locked.reference} on {project.reference}.",
                deep_link=f"/workspace/projects/{project.public_id}",
            )
        return locked


def decline_change_request(
    *,
    client: User,
    change_request: ChangeRequest,
    ip_address: str | None = None,
) -> ChangeRequest:
    with transaction.atomic():
        locked = (
            ChangeRequest.objects.select_for_update()
            .select_related("project")
            .get(pk=change_request.pk)
        )
        if not (client.is_client and locked.project.client_id == client.id):
            raise ForbiddenError("Only the owning client can decline this change request.")
        if locked.status != CS.SENT:
            raise ConflictError(
                f"Only SENT change requests can be declined (current: {locked.status}).",
                code="INVALID_STATE_TRANSITION",
            )

        locked.status = CS.DECLINED
        locked.responded_by = client
        locked.responded_at = timezone.now()
        locked.save(update_fields=["status", "responded_by", "responded_at", "updated_at"])

        _record_activity(
            locked.project,
            actor=client,
            activity_type="CHANGE_REQUEST_DECLINED",
            description=f"Change request {locked.reference} declined.",
        )
        record_audit_log(
            actor=client,
            action="CHANGE_REQUEST_DECLINED",
            object_type="ChangeRequest",
            object_id=locked.public_id,
            description=f"Change request {locked.reference} declined.",
            ip_address=ip_address,
        )
        return locked


def withdraw_change_request(
    *,
    engineer: User,
    change_request: ChangeRequest,
    ip_address: str | None = None,
) -> ChangeRequest:
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can withdraw change requests.")

    with transaction.atomic():
        locked = ChangeRequest.objects.select_for_update().get(pk=change_request.pk)
        if locked.status not in {CS.DRAFT, CS.SENT}:
            raise ConflictError(
                f"Cannot withdraw change request in '{locked.status}' status.",
                code="INVALID_STATE_TRANSITION",
            )
        locked.status = CS.WITHDRAWN
        locked.save(update_fields=["status", "updated_at"])
        record_audit_log(
            actor=engineer,
            action="CHANGE_REQUEST_WITHDRAWN",
            object_type="ChangeRequest",
            object_id=locked.public_id,
            description=f"Change request {locked.reference} withdrawn.",
            ip_address=ip_address,
        )
        return locked
