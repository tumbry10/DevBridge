from django.conf import settings
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel
from apps.projects.models import Visibility


class Document(UUIDModel, TimestampedModel):
    """Unified versioned document linked to either a ServiceRequest or a Project."""

    class DocumentType(models.TextChoices):
        ATTACHMENT = "ATTACHMENT", "Attachment"
        DELIVERABLE = "DELIVERABLE", "Deliverable"
        CONTRACT = "CONTRACT", "Contract"
        OTHER = "OTHER", "Other"

    request = models.ForeignKey(
        "engagements.ServiceRequest",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="documents",
    )
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="documents",
    )
    title = models.CharField(max_length=200)
    document_type = models.CharField(
        max_length=20,
        choices=DocumentType.choices,
        default=DocumentType.ATTACHMENT,
    )
    visibility = models.CharField(
        max_length=12,
        choices=Visibility.choices,
        default=Visibility.CLIENT,
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_documents",
    )
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["request", "visibility"]),
            models.Index(fields=["project", "visibility"]),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.visibility})"


class DocumentVersion(models.Model):
    """Immutable version of a private Document stored outside the web root."""

    document = models.ForeignKey(
        Document,
        on_delete=models.CASCADE,
        related_name="versions",
    )
    version_number = models.PositiveIntegerField(default=1)
    stored_path = models.CharField(max_length=255, unique=True)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=120)
    size_bytes = models.PositiveBigIntegerField()
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_document_versions",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_number"],
                name="unique_document_version_number",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.document.title} v{self.version_number}"
