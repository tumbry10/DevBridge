from decimal import Decimal

from rest_framework import serializers

from apps.projects.models import (
    ChangeRequest,
    Project,
    ProjectActivity,
    ProjectMilestone,
    ProjectUpdate,
    Task,
    Visibility,
)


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


class ProjectActivitySerializer(serializers.ModelSerializer):
    actor_email = serializers.EmailField(source="actor.email", read_only=True, default="")

    class Meta:
        model = ProjectActivity
        fields = ["activity_type", "description", "visibility", "actor_email", "created_at"]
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


class ProjectTransitionSerializer(serializers.Serializer):
    target_status = serializers.ChoiceField(choices=Project.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class ProjectCompleteSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, default="")


class MilestoneDecisionSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="")


class TaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    milestone_public_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    priority = serializers.ChoiceField(
        choices=Task.Priority.choices, required=False, default=Task.Priority.MEDIUM
    )
    visibility = serializers.ChoiceField(
        choices=Visibility.choices, required=False, default=Visibility.INTERNAL
    )
    due_date = serializers.DateField(required=False, allow_null=True, default=None)


class TaskUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=Task.Status.choices, required=False)
    priority = serializers.ChoiceField(choices=Task.Priority.choices, required=False)
    visibility = serializers.ChoiceField(choices=Visibility.choices, required=False)
    due_date = serializers.DateField(required=False, allow_null=True)


class TaskSerializer(serializers.ModelSerializer):
    milestone_public_id = serializers.UUIDField(
        source="milestone.public_id", read_only=True, default=None
    )

    class Meta:
        model = Task
        fields = [
            "public_id",
            "milestone_public_id",
            "title",
            "description",
            "status",
            "priority",
            "visibility",
            "due_date",
            "completed_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class ProjectUpdateCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    body = serializers.CharField()
    visibility = serializers.ChoiceField(
        choices=Visibility.choices, required=False, default=Visibility.CLIENT
    )


class ProjectUpdateSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(source="author.email", read_only=True)

    class Meta:
        model = ProjectUpdate
        fields = ["public_id", "author_email", "title", "body", "visibility", "created_at"]
        read_only_fields = fields


class ChangeRequestCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    amount_delta = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, default=Decimal("0.00")
    )
    currency = serializers.CharField(max_length=3, required=False, default="USD")
    days_delta = serializers.IntegerField(required=False, default=0)
    milestone_changes = serializers.ListField(
        child=serializers.DictField(), required=False, default=list
    )


class ChangeRequestSerializer(serializers.ModelSerializer):
    project_public_id = serializers.UUIDField(source="project.public_id", read_only=True)

    class Meta:
        model = ChangeRequest
        fields = [
            "public_id",
            "reference",
            "project_public_id",
            "title",
            "description",
            "amount_delta",
            "currency",
            "days_delta",
            "milestone_changes",
            "status",
            "responded_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
