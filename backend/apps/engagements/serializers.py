from rest_framework import serializers

from apps.engagements.models import RequestStatusHistory, ServiceRequest


class ServiceRequestCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    requirements = serializers.CharField(required=False, allow_blank=True, default="")
    budget_range = serializers.ChoiceField(
        choices=ServiceRequest.BudgetRange.choices,
        required=False,
        default=ServiceRequest.BudgetRange.NOT_SURE,
    )
    timeline = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    expected_deadline = serializers.DateField(required=False, allow_null=True, default=None)


class ServiceRequestTransitionSerializer(serializers.Serializer):
    target_status = serializers.ChoiceField(choices=ServiceRequest.Status.choices)
    note = serializers.CharField(required=False, allow_blank=True, default="")


class RequestStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_email = serializers.EmailField(source="changed_by.email", read_only=True, default="")

    class Meta:
        model = RequestStatusHistory
        fields = ["previous_status", "new_status", "changed_by_email", "note", "created_at"]
        read_only_fields = fields


class ServiceRequestSerializer(serializers.ModelSerializer):
    client_email = serializers.EmailField(source="client.email", read_only=True, default="")
    client_name = serializers.SerializerMethodField()
    client_status_label = serializers.CharField(read_only=True)
    budget_range_label = serializers.CharField(source="get_budget_range_display", read_only=True)

    class Meta:
        model = ServiceRequest
        fields = [
            "public_id",
            "reference",
            "client_email",
            "client_name",
            "title",
            "description",
            "requirements",
            "budget_range",
            "budget_range_label",
            "timeline",
            "expected_deadline",
            "status",
            "client_status_label",
            "is_draft",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_client_name(self, obj: ServiceRequest) -> str:
        if obj.client and hasattr(obj.client, "client_profile"):
            return obj.client.client_profile.full_name
        return obj.guest_name or ""


class ServiceRequestDetailSerializer(ServiceRequestSerializer):
    status_history = RequestStatusHistorySerializer(many=True, read_only=True)

    class Meta(ServiceRequestSerializer.Meta):
        fields = ServiceRequestSerializer.Meta.fields + ["status_history"]
        read_only_fields = fields
