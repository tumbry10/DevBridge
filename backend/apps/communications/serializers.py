from rest_framework import serializers

from apps.communications.models import CannedReply, Conversation, Message


class CannedReplySerializer(serializers.ModelSerializer):
    class Meta:
        model = CannedReply
        fields = ["id", "title", "category", "body", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class ConversationCreateSerializer(serializers.Serializer):
    request_public_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    is_general = serializers.BooleanField(required=False, default=False)


class MessageCreateSerializer(serializers.Serializer):
    body = serializers.CharField()


class MessageSerializer(serializers.ModelSerializer):
    sender_email = serializers.EmailField(source="sender.email", read_only=True)
    sender_role = serializers.CharField(source="sender.role", read_only=True)

    class Meta:
        model = Message
        fields = ["public_id", "sender_email", "sender_role", "body", "created_at", "read_at"]
        read_only_fields = fields


class ConversationSerializer(serializers.ModelSerializer):
    client_email = serializers.EmailField(source="client.email", read_only=True)
    request_public_id = serializers.UUIDField(
        source="request.public_id", read_only=True, default=None
    )
    request_reference = serializers.CharField(
        source="request.reference", read_only=True, default=""
    )
    request_title = serializers.CharField(source="request.title", read_only=True, default="")
    last_message_preview = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = [
            "public_id",
            "client_email",
            "request_public_id",
            "request_reference",
            "request_title",
            "is_general",
            "last_message_preview",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_last_message_preview(self, obj: Conversation) -> str:
        last = obj.messages.order_by("-created_at", "-id").first()
        return last.body[:120] if last else ""
