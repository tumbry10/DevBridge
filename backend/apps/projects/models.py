from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.core.exceptions import ForbiddenError
from apps.core.models import TimestampedModel, UUIDModel


class Visibility(models.TextChoices):
    INTERNAL = "INTERNAL", "Internal (Engineer only)"
    CLIENT = "CLIENT", "Client visible"


class Project(UUIDModel, TimestampedModel):
    """Active delivery project created atomically from an accepted Proposal."""

    class Status(models.TextChoices):
        PLANNING = "PLANNING", "Kick-off"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        AWAITING_CLIENT = "AWAITING_CLIENT", "Waiting on your input"
        ON_HOLD = "ON_HOLD", "On hold"
        IN_REVIEW = "IN_REVIEW", "Ready for your review"
        REVISION = "REVISION", "Making updates"
        DELIVERED = "DELIVERED", "Ready for final sign-off"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    request = models.OneToOneField(
        "engagements.ServiceRequest",
        on_delete=models.PROTECT,
        related_name="project",
    )
    accepted_proposal = models.OneToOneField(
        "proposals.Proposal",
        on_delete=models.PROTECT,
        related_name="project",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="projects",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.PLANNING,
    )
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client", "status"]),
        ]

    @property
    def client_status_label(self) -> str:
        return self.get_status_display()

    @property
    def progress(self) -> int:
        """Compute progress dynamically from approved milestones (never stored manually)."""
        milestones = list(self.milestones.all())
        if not milestones:
            return 0
        approved = sum(1 for m in milestones if m.status == ProjectMilestone.Status.APPROVED)
        return round((approved / len(milestones)) * 100)

    def __str__(self) -> str:
        return f"{self.reference} — {self.title}"


class ProjectMilestone(UUIDModel):
    """Project milestone copied from ProposalMilestone upon proposal acceptance."""

    class Status(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not started"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        SUBMITTED_FOR_REVIEW = "SUBMITTED_FOR_REVIEW", "Submitted for review"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes requested"
        APPROVED = "APPROVED", "Approved"

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="milestones",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.NOT_STARTED,
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    submitted_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["sort_order", "id"]

    @property
    def status_label(self) -> str:
        return self.get_status_display()

    def __str__(self) -> str:
        return f"{self.project.reference} · {self.title}"


class MilestoneApproval(models.Model):
    """Append-only record of milestone approvals, change requests, and engineer overrides."""

    class Decision(models.TextChoices):
        APPROVED = "APPROVED", "Approved"
        CHANGES_REQUESTED = "CHANGES_REQUESTED", "Changes requested"

    milestone = models.ForeignKey(
        ProjectMilestone,
        on_delete=models.PROTECT,
        related_name="approvals",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="milestone_approvals",
    )
    decision = models.CharField(max_length=24, choices=Decision.choices)
    is_engineer_override = models.BooleanField(default=False)
    comment = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def delete(self, *args, **kwargs):
        raise ForbiddenError(
            "Milestone approvals are append-only and cannot be deleted.",
            code="HISTORY_IMMUTABLE",
        )


class Task(UUIDModel, TimestampedModel):
    """Engineer-managed project task with explicit INTERNAL or CLIENT visibility."""

    class Status(models.TextChoices):
        TO_DO = "TO_DO", "To do"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        BLOCKED = "BLOCKED", "Blocked"
        DONE = "DONE", "Done"

    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    milestone = models.ForeignKey(
        ProjectMilestone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TO_DO)
    priority = models.CharField(max_length=12, choices=Priority.choices, default=Priority.MEDIUM)
    visibility = models.CharField(
        max_length=12,
        choices=Visibility.choices,
        default=Visibility.INTERNAL,
    )
    due_date = models.DateField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status", "visibility"]),
        ]

    def __str__(self) -> str:
        return f"{self.project.reference}: {self.title} ({self.visibility})"


class ChangeRequest(UUIDModel, TimestampedModel):
    """In-flight scope/schedule/milestone adjustment on an active Project."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="change_requests",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    amount_delta = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    currency = models.CharField(max_length=3, default="USD")
    days_delta = models.IntegerField(default=0)
    milestone_changes = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_change_requests",
    )
    responded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="responded_change_requests",
    )
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.reference} — {self.title}"


class ProjectUpdate(UUIDModel):
    """Progress update posted on a project (INTERNAL or CLIENT visible)."""

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="updates",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="project_updates",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    visibility = models.CharField(
        max_length=12,
        choices=Visibility.choices,
        default=Visibility.CLIENT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ProjectActivity(models.Model):
    """Append-only activity timeline for a project."""

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="activities",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_activities",
    )
    activity_type = models.CharField(max_length=64)
    description = models.TextField()
    visibility = models.CharField(
        max_length=12,
        choices=Visibility.choices,
        default=Visibility.CLIENT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def delete(self, *args, **kwargs):
        raise ForbiddenError(
            "Project activities are append-only and cannot be deleted.",
            code="HISTORY_IMMUTABLE",
        )
