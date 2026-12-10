from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer, IsEngineer
from apps.communications.models import CannedReply, Conversation, Message
from apps.communications.serializers import (
    CannedReplySerializer,
    ConversationCreateSerializer,
    ConversationSerializer,
    MessageCreateSerializer,
    MessageSerializer,
)
from apps.communications.services import (
    get_or_create_engagement_conversation,
    get_or_create_general_conversation,
    send_message,
)
from apps.core.exceptions import NotFoundError, ValidationDomainError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.engagements.models import ServiceRequest


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@extend_schema(methods=["GET"], responses={200: ConversationSerializer(many=True)})
@extend_schema(
    methods=["POST"],
    request=ConversationCreateSerializer,
    responses={200: ConversationSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def conversation_list_create(request):
    """List participant-scoped conversations or open an engagement/general thread."""
    if request.method == "GET":
        qs = scope_for_user(
            Conversation.objects.select_related("client", "request").prefetch_related("messages"),
            request.user,
            owner_field="client",
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(ConversationSerializer(page, many=True).data)

    serializer = ConversationCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    if data.get("request_public_id"):
        req_obj = (
            scope_for_user(ServiceRequest.objects.select_related("client"), request.user)
            .filter(public_id=data["request_public_id"])
            .first()
        )
        if req_obj is None:
            raise NotFoundError("Service request not found.")
        conv = get_or_create_engagement_conversation(service_request=req_obj)
    elif data.get("is_general") and request.user.is_client:
        conv = get_or_create_general_conversation(client=request.user)
    else:
        raise ValidationDomainError("Provide a request_public_id or set is_general=true.")

    return Response(ConversationSerializer(conv).data, status=status.HTTP_200_OK)


@extend_schema(methods=["GET"], responses={200: MessageSerializer(many=True)})
@extend_schema(
    methods=["POST"], request=MessageCreateSerializer, responses={201: MessageSerializer}
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def conversation_messages(request, public_id):
    """List or post messages in a participant-scoped conversation."""
    conv = (
        scope_for_user(
            Conversation.objects.select_related("client", "request"),
            request.user,
            owner_field="client",
        )
        .filter(public_id=public_id)
        .first()
    )
    if conv is None:
        raise NotFoundError("Conversation not found.")

    if request.method == "GET":
        qs = Message.objects.select_related("sender").filter(conversation=conv)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(MessageSerializer(page, many=True).data)

    serializer = MessageCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    msg = send_message(
        sender=request.user,
        conversation=conv,
        body=serializer.validated_data["body"],
        ip_address=_client_ip(request),
    )
    return Response(MessageSerializer(msg).data, status=status.HTTP_201_CREATED)


@extend_schema(methods=["GET"], responses={200: CannedReplySerializer(many=True)})
@extend_schema(
    methods=["POST"], request=CannedReplySerializer, responses={201: CannedReplySerializer}
)
@api_view(["GET", "POST"])
@permission_classes([IsEngineer])
def workspace_canned_replies(request):
    """List or create engineer-only canned replies."""
    if request.method == "GET":
        return Response(
            CannedReplySerializer(CannedReply.objects.all(), many=True).data,
            status=status.HTTP_200_OK,
        )

    serializer = CannedReplySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    reply = serializer.save()
    return Response(CannedReplySerializer(reply).data, status=status.HTTP_201_CREATED)


@extend_schema(responses={204: None})
@api_view(["DELETE"])
@permission_classes([IsEngineer])
def workspace_canned_reply_detail(request, pk):
    """Delete an engineer-only canned reply."""
    reply = CannedReply.objects.filter(pk=pk).first()
    if reply is None:
        raise NotFoundError("Canned reply not found.")
    reply.delete()
    return Response(status=status.HTTP_204_NO_CONTENT)
