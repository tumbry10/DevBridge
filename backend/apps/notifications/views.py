from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer
from apps.core.exceptions import NotFoundError
from apps.core.pagination import StandardPagination
from apps.notifications.models import Notification, NotificationPreference
from apps.notifications.serializers import (
    NotificationPreferenceSerializer,
    NotificationPreferenceUpdateSerializer,
    NotificationSerializer,
)
from apps.notifications.services import (
    mark_all_notifications_read,
    mark_notification_read,
    update_notification_preference,
)


@extend_schema(responses={200: NotificationSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def notification_list(request):
    """List in-app notifications for the authenticated user."""
    qs = Notification.objects.filter(recipient=request.user)
    is_read = request.query_params.get("is_read")
    if is_read is not None:
        if is_read.lower() == "true":
            qs = qs.filter(is_read=True)
        elif is_read.lower() == "false":
            qs = qs.filter(is_read=False)

    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(NotificationSerializer(page, many=True).data)


@extend_schema(responses={200: NotificationSerializer})
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def notification_mark_read(request, public_id):
    """Mark one notification belonging to the authenticated user as read."""
    notification = Notification.objects.filter(
        recipient=request.user,
        public_id=public_id,
    ).first()
    if notification is None:
        raise NotFoundError("Notification not found.")

    updated = mark_notification_read(notification=notification)
    return Response(NotificationSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: dict})
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def notification_mark_all_read(request):
    """Mark all unread notifications for the authenticated user as read."""
    count = mark_all_notifications_read(user=request.user)
    return Response({"marked_read": count}, status=status.HTTP_200_OK)


@extend_schema(
    methods=["GET"],
    responses={200: NotificationPreferenceSerializer(many=True)},
)
@extend_schema(
    methods=["PATCH"],
    request=NotificationPreferenceUpdateSerializer,
    responses={200: NotificationPreferenceSerializer},
)
@api_view(["GET", "PATCH"])
@permission_classes([IsClientOrEngineer])
def notification_preferences(request):
    """List or update the current user's notification preferences."""
    if request.method == "GET":
        prefs = NotificationPreference.objects.filter(user=request.user)
        return Response(
            NotificationPreferenceSerializer(prefs, many=True).data,
            status=status.HTTP_200_OK,
        )

    serializer = NotificationPreferenceUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    pref = update_notification_preference(
        user=request.user,
        **serializer.validated_data,
    )
    return Response(NotificationPreferenceSerializer(pref).data, status=status.HTTP_200_OK)
