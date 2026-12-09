from django.conf import settings
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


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
