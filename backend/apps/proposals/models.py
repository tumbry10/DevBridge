from django.conf import settings
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class ProposalTemplate(TimestampedModel):
    """Reusable proposal template managed by the engineer."""

    name = models.CharField(max_length=150)
    service = models.ForeignKey(
        "content.Service",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="proposal_templates",
    )
    default_scope = models.TextField(blank=True, default="")
    default_assumptions = models.TextField(blank=True, default="")
    default_exclusions = models.TextField(blank=True, default="")
    default_terms = models.TextField(blank=True, default="")
    default_deliverables = models.JSONField(default=list, blank=True)
    default_milestones = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Proposal(UUIDModel, TimestampedModel):
    """Versioned commercial and technical proposal linked to a ServiceRequest."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SENT = "SENT", "Sent"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        EXPIRED = "EXPIRED", "Expired"
        SUPERSEDED = "SUPERSEDED", "Superseded"
        WITHDRAWN = "WITHDRAWN", "Withdrawn"

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    request = models.ForeignKey(
        "engagements.ServiceRequest",
        on_delete=models.PROTECT,
        related_name="proposals",
    )
    version = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=200)
    scope = models.TextField()
    assumptions = models.TextField(blank=True, default="")
    exclusions = models.TextField(blank=True, default="")
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    estimated_days = models.PositiveIntegerField()
    terms = models.TextField(blank=True, default="")
    valid_until = models.DateField()
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_proposals",
    )

    class Meta:
        ordering = ["-version", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["request", "version"],
                name="unique_proposal_request_version",
            ),
        ]
        indexes = [
            models.Index(fields=["request", "status"]),
            models.Index(fields=["status", "valid_until"]),
        ]

    def __str__(self) -> str:
        return f"{self.reference} (v{self.version}) — {self.title}"


class ProposalDeliverable(models.Model):
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="deliverables",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return self.title


class ProposalMilestone(models.Model):
    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.CASCADE,
        related_name="milestones",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    amount = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    estimated_days = models.PositiveIntegerField(null=True, blank=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return self.title


class ProposalResponse(models.Model):
    """Append-only record of a client accepting or declining a proposal."""

    class ResponseChoice(models.TextChoices):
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"

    proposal = models.ForeignKey(
        Proposal,
        on_delete=models.PROTECT,
        related_name="responses",
    )
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="proposal_responses",
    )
    response = models.CharField(max_length=16, choices=ResponseChoice.choices)
    comments = models.TextField(blank=True, default="")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True, default="")
    responded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-responded_at"]

    def __str__(self) -> str:
        return f"{self.proposal.reference}: {self.response}"
