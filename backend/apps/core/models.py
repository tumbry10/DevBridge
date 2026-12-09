import uuid

from django.db import models


class TimestampedModel(models.Model):
    """Abstract base model with UTC created_at and updated_at timestamps."""

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    """Abstract base model providing an externally safe UUID public_id."""

    public_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )

    class Meta:
        abstract = True


class ReferenceCounter(models.Model):
    """Yearly-resetting counter for human-readable references (e.g. REQ-2026-0001)."""

    class Prefix(models.TextChoices):
        ENQUIRY = "ENQ", "Enquiry"
        REQUEST = "REQ", "Service Request"
        PROPOSAL = "PRP", "Proposal"
        PROJECT = "PRJ", "Project"
        CHANGE_REQUEST = "CHG", "Change Request"

    prefix = models.CharField(max_length=3, choices=Prefix.choices)
    year = models.PositiveSmallIntegerField()
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["prefix", "year"],
                name="unique_reference_counter_prefix_year",
            ),
        ]
        ordering = ["prefix", "-year"]

    def __str__(self) -> str:
        return f"{self.prefix}-{self.year}: {self.last_number}"
