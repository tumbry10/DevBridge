from rest_framework import serializers

from apps.projects.models import Project, ProjectMilestone


class ProjectMilestoneSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(read_only=True)

    class Meta:
        model = ProjectMilestone
        fields = [
            "public_id",
            "title",
            "description",
            "amount",
            "due_date",
            "status",
            "status_label",
            "sort_order",
            "submitted_at",
            "approved_at",
        ]
        read_only_fields = fields


class ProjectSerializer(serializers.ModelSerializer):
    request_public_id = serializers.UUIDField(source="request.public_id", read_only=True)
    request_reference = serializers.CharField(source="request.reference", read_only=True)
    proposal_public_id = serializers.UUIDField(source="accepted_proposal.public_id", read_only=True)
    proposal_reference = serializers.CharField(source="accepted_proposal.reference", read_only=True)
    client_email = serializers.EmailField(source="client.email", read_only=True)
    client_status_label = serializers.CharField(read_only=True)
    progress = serializers.IntegerField(read_only=True)
    milestones = ProjectMilestoneSerializer(many=True, read_only=True)

    class Meta:
        model = Project
        fields = [
            "public_id",
            "reference",
            "request_public_id",
            "request_reference",
            "proposal_public_id",
            "proposal_reference",
            "client_email",
            "title",
            "description",
            "status",
            "client_status_label",
            "progress",
            "start_date",
            "due_date",
            "completed_at",
            "milestones",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
