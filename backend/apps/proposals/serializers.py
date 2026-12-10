from rest_framework import serializers

from apps.proposals.models import (
    Proposal,
    ProposalDeliverable,
    ProposalMilestone,
    ProposalTemplate,
)


class ProposalTemplateSerializer(serializers.ModelSerializer):
    service_slug = serializers.CharField(source="service.slug", read_only=True, default="")

    class Meta:
        model = ProposalTemplate
        fields = [
            "id",
            "name",
            "service_slug",
            "default_scope",
            "default_assumptions",
            "default_exclusions",
            "default_terms",
            "default_deliverables",
            "default_milestones",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "service_slug", "created_at", "updated_at"]


class ProposalDeliverableInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    sort_order = serializers.IntegerField(min_value=0, required=False)


class ProposalMilestoneInputSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, required=False, allow_null=True, default=None
    )
    estimated_days = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    sort_order = serializers.IntegerField(min_value=0, required=False)


class ProposalCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    scope = serializers.CharField()
    assumptions = serializers.CharField(required=False, allow_blank=True, default="")
    exclusions = serializers.CharField(required=False, allow_blank=True, default="")
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=0)
    currency = serializers.CharField(max_length=3, required=False, default="USD")
    estimated_days = serializers.IntegerField(min_value=1)
    terms = serializers.CharField(required=False, allow_blank=True, default="")
    valid_until = serializers.DateField()
    deliverables = ProposalDeliverableInputSerializer(many=True, required=False, default=list)
    milestones = ProposalMilestoneInputSerializer(many=True, required=False, default=list)


class ProposalUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200, required=False)
    scope = serializers.CharField(required=False)
    assumptions = serializers.CharField(required=False, allow_blank=True)
    exclusions = serializers.CharField(required=False, allow_blank=True)
    total_amount = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False
    )
    currency = serializers.CharField(max_length=3, required=False)
    estimated_days = serializers.IntegerField(min_value=1, required=False)
    terms = serializers.CharField(required=False, allow_blank=True)
    valid_until = serializers.DateField(required=False)
    deliverables = ProposalDeliverableInputSerializer(many=True, required=False)
    milestones = ProposalMilestoneInputSerializer(many=True, required=False)


class ProposalDecisionSerializer(serializers.Serializer):
    comments = serializers.CharField(required=False, allow_blank=True, default="")


class ProposalExtendSerializer(serializers.Serializer):
    valid_until = serializers.DateField()
    note = serializers.CharField(required=False, allow_blank=True, default="")


class ProposalDeliverableSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProposalDeliverable
        fields = ["title", "description", "sort_order"]
        read_only_fields = fields


class ProposalMilestoneSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProposalMilestone
        fields = ["title", "description", "amount", "estimated_days", "sort_order"]
        read_only_fields = fields


class ProposalSerializer(serializers.ModelSerializer):
    request_public_id = serializers.UUIDField(source="request.public_id", read_only=True)
    request_reference = serializers.CharField(source="request.reference", read_only=True)
    deliverables = ProposalDeliverableSerializer(many=True, read_only=True)
    milestones = ProposalMilestoneSerializer(many=True, read_only=True)

    class Meta:
        model = Proposal
        fields = [
            "public_id",
            "reference",
            "request_public_id",
            "request_reference",
            "version",
            "title",
            "scope",
            "assumptions",
            "exclusions",
            "total_amount",
            "currency",
            "estimated_days",
            "terms",
            "valid_until",
            "status",
            "sent_at",
            "deliverables",
            "milestones",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields
