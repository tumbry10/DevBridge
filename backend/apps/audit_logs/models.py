from django.conf import settings
from django.db import models

from apps.core.exceptions import ForbiddenError


class AuditLog(models.Model):
    """Append-only audit trail for security, state transitions, and overrides."""

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    action = models.CharField(max_length=100, db_index=True)
    object_type = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64)
    description = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["object_type", "object_id", "created_at"]),
        ]

    def delete(self, *args, **kwargs):
        raise ForbiddenError(
            "Audit logs are append-only and cannot be deleted.",
            code="AUDIT_LOG_IMMUTABLE",
        )

    def __str__(self) -> str:
        return f"[{self.action}] {self.object_type}:{self.object_id}"
