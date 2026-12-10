from rest_framework import serializers

from apps.engagements.models import Enquiry, RequestAnswer, RequestStatusHistory, ServiceRequest


class RequestAnswerInputSerializer(serializers.Serializer):
    question_id = serializers.IntegerField()
    answer_value = serializers.JSONField()


class ServiceRequestCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=200)
    description = serializers.CharField()
    service_slug = serializers.SlugField(
        required=False, allow_blank=True, allow_null=True, default=None
    )
    requirements = serializers.CharField(required=False, allow_blank=True, default="")
    budget_range = serializers.ChoiceField(
        choices=ServiceRequest.BudgetRange.choices,
        required=False,
        default=ServiceRequest.BudgetRange.NOT_SURE,
    )
    timeline = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    expected_deadline = serializers.DateField(required=False, allow_null=True, default=None)
    answers = RequestAnswerInputSerializer(many=True, required=False, default=list)


class GuestRequestCreateSerializer(ServiceRequestCreateSerializer):
    guest_name = serializers.CharField(max_length=150)
    guest_email = serializers.EmailField(max_length=254)
    consent = serializers.BooleanField()
    website = serializers.CharField(required=False, allow_blank=True, default="")
    turnstile_token = serializers.CharField(required=False, allow_blank=True, default="")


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


class RequestAnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestAnswer
        fields = ["question_label_snapshot", "answer_value"]
        read_only_fields = fields


class ServiceRequestDetailSerializer(ServiceRequestSerializer):
    status_history = RequestStatusHistorySerializer(many=True, read_only=True)
    answers = RequestAnswerSerializer(many=True, read_only=True)
    service_title = serializers.CharField(source="service.title", read_only=True, default="")

    class Meta(ServiceRequestSerializer.Meta):
        fields = ServiceRequestSerializer.Meta.fields + [
            "service_title",
            "answers",
            "status_history",
        ]
        read_only_fields = fields


class WorkspaceEnquirySerializer(serializers.ModelSerializer):
    converted_request_public_id = serializers.UUIDField(
        source="converted_request.public_id", read_only=True, default=None
    )
    converted_request_reference = serializers.CharField(
        source="converted_request.reference", read_only=True, default=""
    )

    class Meta:
        model = Enquiry
        fields = [
            "public_id",
            "reference",
            "name",
            "email",
            "company",
            "subject",
            "message",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "status",
            "converted_request_public_id",
            "converted_request_reference",
            "created_at",
        ]
        read_only_fields = fields
