from django.conf import settings
from django.db import models

from apps.core.models import TimestampedModel, UUIDModel


class Conversation(UUIDModel, TimestampedModel):
    """One threaded conversation per engagement (carried request -> project) or general client thread."""

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversations",
    )
    request = models.OneToOneField(
        "engagements.ServiceRequest",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="conversation",
    )
    is_general = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        if self.request:
            return f"Conversation for {self.request.reference}"
        return f"General conversation ({self.client.email})"


class Message(UUIDModel):
    """Message inside an engagement or general conversation."""

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["conversation", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.sender.email}: {self.body[:40]}"


class CannedReply(TimestampedModel):
    """Engineer-only reusable response templates for workspace conversations."""

    title = models.CharField(max_length=150)
    category = models.CharField(max_length=80, blank=True, default="General")
    body = models.TextField()

    class Meta:
        ordering = ["category", "title"]
        verbose_name_plural = "Canned Replies"

    def __str__(self) -> str:
        return self.title
