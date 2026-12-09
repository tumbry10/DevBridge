"""Conversation and messaging domain services."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.communications.models import Conversation, Message
from apps.core.exceptions import ForbiddenError, ValidationDomainError
from apps.engagements.models import ServiceRequest
from apps.engagements.services import transition_request
from apps.notifications.services import dispatch_notification


def get_or_create_engagement_conversation(*, service_request: ServiceRequest) -> Conversation:
    """Return the single engagement Conversation for a ServiceRequest (reused by Project)."""
    if service_request.client is None:
        raise ValidationDomainError("Cannot open a conversation for an unverified guest request.")

    conv, _ = Conversation.objects.get_or_create(
        request=service_request,
        defaults={"client": service_request.client, "is_general": False},
    )
    return conv


def get_or_create_general_conversation(*, client: User) -> Conversation:
    """Return the general conversation thread for a client."""
    if not client.is_client:
        raise ValidationDomainError("General conversations belong to client accounts.")

    conv = Conversation.objects.filter(
        client=client,
        request__isnull=True,
        is_general=True,
    ).first()
    if conv is None:
        conv = Conversation.objects.create(client=client, request=None, is_general=True)
    return conv


def send_message(
    *,
    sender: User,
    conversation: Conversation,
    body: str,
    ip_address: str | None = None,
) -> Message:
    """Send a message inside a participant-verified conversation."""
    cleaned = (body or "").strip()
    if not cleaned:
        raise ValidationDomainError(
            "Message body cannot be empty.",
            fields={"body": ["Please enter a message."]},
        )

    if not sender.is_engineer and conversation.client_id != sender.id:
        raise ForbiddenError("You are not a participant in this conversation.")

    with transaction.atomic():
        msg = Message.objects.create(
            conversation=conversation,
            sender=sender,
            body=cleaned,
        )
        Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())

        # If client replies while request is AWAITING_CLIENT -> auto-transition to IN_REVIEW
        if (
            sender.is_client
            and conversation.request_id
            and conversation.request.status == ServiceRequest.Status.AWAITING_CLIENT
        ):
            transition_request(
                service_request=conversation.request,
                target_status=ServiceRequest.Status.IN_REVIEW,
                actor=sender,
                note="Client replied in engagement conversation.",
                allow_system=False,
                ip_address=ip_address,
            )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        recipient = engineer if sender.is_client else conversation.client
        if recipient:
            context_label = (
                conversation.request.reference if conversation.request else "General Thread"
            )
            dispatch_notification(
                recipient=recipient,
                event_type="NEW_MESSAGE",
                title=f"New message ({context_label})",
                message=f"{sender.email}: {cleaned[:160]}",
                deep_link="/workspace/messages" if recipient.is_engineer else "/portal/messages",
            )
        return msg
