from rest_framework import serializers

from apps.notifications.models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = [
            "public_id",
            "event_type",
            "title",
            "message",
            "deep_link",
            "is_read",
            "read_at",
            "created_at",
        ]
        read_only_fields = fields


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationPreference
        fields = ["event_type", "email_enabled", "in_app_enabled"]


class NotificationPreferenceUpdateSerializer(serializers.Serializer):
    event_type = serializers.CharField(max_length=64)
    email_enabled = serializers.BooleanField(default=True)
    in_app_enabled = serializers.BooleanField(default=True)
