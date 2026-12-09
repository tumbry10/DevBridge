from rest_framework import serializers

from apps.content.models import (
    IntakeQuestion,
    PortfolioImage,
    PortfolioProject,
    Service,
    Technology,
)
from apps.engagements.models import Enquiry


class PublicServiceSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)

    class Meta:
        model = Service
        fields = [
            "title",
            "slug",
            "category_name",
            "category_slug",
            "summary",
            "description",
            "deliverables_summary",
            "starting_price",
            "currency",
            "estimated_days",
            "is_featured",
        ]
        read_only_fields = fields


class IntakeQuestionSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntakeQuestion
        fields = ["id", "label", "help_text", "field_type", "options", "is_required", "sort_order"]
        read_only_fields = fields


class TechnologySerializer(serializers.ModelSerializer):
    class Meta:
        model = Technology
        fields = ["name", "slug", "category"]
        read_only_fields = fields


class PortfolioImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioImage
        fields = ["image", "caption", "display_order"]
        read_only_fields = fields


class PublicPortfolioSerializer(serializers.ModelSerializer):
    technologies = TechnologySerializer(many=True, read_only=True)
    images = PortfolioImageSerializer(many=True, read_only=True)

    class Meta:
        model = PortfolioProject
        fields = [
            "title",
            "slug",
            "summary",
            "problem",
            "solution",
            "result",
            "client_label",
            "technologies",
            "images",
            "completion_date",
            "project_url",
            "is_featured",
        ]
        read_only_fields = fields


class PublicEnquiryCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    company = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    subject = serializers.CharField(max_length=200)
    message = serializers.CharField()
    consent = serializers.BooleanField()
    website = serializers.CharField(required=False, allow_blank=True, default="")
    turnstile_token = serializers.CharField(required=False, allow_blank=True, default="")
    utm_source = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    utm_medium = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    utm_campaign = serializers.CharField(
        max_length=100, required=False, allow_blank=True, default=""
    )


class PublicEnquiryResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Enquiry
        fields = ["public_id", "reference", "status", "created_at"]
        read_only_fields = fields
