from rest_framework import serializers

from apps.documents.models import Document, DocumentVersion
from apps.projects.models import Visibility


class DocumentVersionSerializer(serializers.ModelSerializer):
    uploaded_by_email = serializers.EmailField(source="uploaded_by.email", read_only=True)

    class Meta:
        model = DocumentVersion
        fields = [
            "version_number",
            "original_filename",
            "mime_type",
            "size_bytes",
            "uploaded_by_email",
            "created_at",
        ]
        read_only_fields = fields


class DocumentSerializer(serializers.ModelSerializer):
    request_public_id = serializers.UUIDField(
        source="request.public_id", read_only=True, default=None
    )
    project_public_id = serializers.UUIDField(
        source="project.public_id", read_only=True, default=None
    )
    versions = DocumentVersionSerializer(many=True, read_only=True)

    class Meta:
        model = Document
        fields = [
            "public_id",
            "request_public_id",
            "project_public_id",
            "title",
            "document_type",
            "visibility",
            "is_archived",
            "versions",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    title = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    request_public_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    project_public_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    document_type = serializers.ChoiceField(
        choices=Document.DocumentType.choices,
        required=False,
        default=Document.DocumentType.ATTACHMENT,
    )
    visibility = serializers.ChoiceField(
        choices=Visibility.choices,
        required=False,
        default=Visibility.CLIENT,
    )


class DocumentVersionUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
