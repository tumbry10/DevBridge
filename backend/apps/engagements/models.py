from django.conf import settings
from django.db import models

from apps.core.exceptions import ForbiddenError
from apps.core.models import TimestampedModel, UUIDModel


class ServiceRequest(UUIDModel, TimestampedModel):
    """Client software engineering service request."""

    class Status(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Pending email verification"
        SUBMITTED = "SUBMITTED", "Received"
        IN_REVIEW = "IN_REVIEW", "Being reviewed"
        AWAITING_CLIENT = "AWAITING_CLIENT", "We need more information"
        PROPOSAL_SENT = "PROPOSAL_SENT", "Proposal ready"
        WON = "WON", "Accepted"
        LOST = "LOST", "Not proceeding"
        NOT_A_FIT = "NOT_A_FIT", "Unable to take on"
        CANCELLED = "CANCELLED", "Cancelled"
        CLOSED = "CLOSED", "Closed"

    class BudgetRange(models.TextChoices):
        UNDER_1K = "UNDER_1K", "Under $1,000"
        RANGE_1K_5K = "1K_5K", "$1,000 – $5,000"
        RANGE_5K_15K = "5K_15K", "$5,000 – $15,000"
        OVER_15K = "15K_PLUS", "$15,000+"
        NOT_SURE = "NOT_SURE", "Not sure yet"

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="service_requests",
    )
    guest_email = models.EmailField(max_length=254, blank=True, default="")
    guest_name = models.CharField(max_length=150, blank=True, default="")
    service = models.ForeignKey(
        "content.Service",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_requests",
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    requirements = models.TextField(blank=True, default="")
    budget_range = models.CharField(
        max_length=24,
        choices=BudgetRange.choices,
        default=BudgetRange.NOT_SURE,
    )
    timeline = models.CharField(max_length=100, blank=True, default="")
    expected_deadline = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=24,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    is_draft = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["client", "status"]),
            models.Index(fields=["status", "created_at"]),
        ]

    @property
    def client_status_label(self) -> str:
        return self.get_status_display()

    def __str__(self) -> str:
        return f"{self.reference} — {self.title}"


class RequestAnswer(models.Model):
    """Snapshot of a client's answer to a service-specific IntakeQuestion."""

    request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    question = models.ForeignKey(
        "content.IntakeQuestion",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="request_answers",
    )
    question_label_snapshot = models.CharField(max_length=255)
    answer_value = models.JSONField(default=str, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["request", "question"],
                name="unique_request_answer_per_question",
            ),
        ]
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.request.reference}: {self.question_label_snapshot}"


class RequestStatusHistory(models.Model):
    """Append-only history of every ServiceRequest status change."""

    request = models.ForeignKey(
        ServiceRequest,
        on_delete=models.CASCADE,
        related_name="status_history",
    )
    previous_status = models.CharField(max_length=24, blank=True, default="")
    new_status = models.CharField(max_length=24)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="request_status_changes",
    )
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def delete(self, *args, **kwargs):
        raise ForbiddenError(
            "Request status history is append-only and cannot be deleted.",
            code="HISTORY_IMMUTABLE",
        )

    def __str__(self) -> str:
        return f"{self.request.reference}: {self.previous_status} -> {self.new_status}"


class Enquiry(UUIDModel):
    """Public contact enquiry with UTM attribution, consent, and conversion link."""

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        REPLIED = "REPLIED", "Replied"
        CONVERTED = "CONVERTED", "Converted"
        ARCHIVED = "ARCHIVED", "Archived"

    reference = models.CharField(max_length=20, unique=True, db_index=True)
    name = models.CharField(max_length=150)
    email = models.EmailField(max_length=254)
    company = models.CharField(max_length=150, blank=True, default="")
    subject = models.CharField(max_length=200)
    message = models.TextField()
    utm_source = models.CharField(max_length=100, blank=True, default="")
    utm_medium = models.CharField(max_length=100, blank=True, default="")
    utm_campaign = models.CharField(max_length=100, blank=True, default="")
    consent_given_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    converted_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="source_enquiry",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Enquiries"

    def __str__(self) -> str:
        return f"{self.reference} — {self.subject}"
