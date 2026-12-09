from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.content.models import PortfolioProject, Service
from apps.content.serializers import (
    IntakeQuestionSerializer,
    PublicEnquiryCreateSerializer,
    PublicEnquiryResponseSerializer,
    PublicPortfolioSerializer,
    PublicServiceSerializer,
)
from apps.core.exceptions import NotFoundError
from apps.core.pagination import StandardPagination
from apps.engagements.serializers import GuestRequestCreateSerializer, ServiceRequestSerializer
from apps.engagements.services import submit_enquiry, submit_guest_request
from apps.engagements.throttles import PublicEnquiryThrottle, PublicGuestRequestThrottle


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@extend_schema(responses={200: PublicServiceSerializer(many=True)})
@api_view(["GET"])
@permission_classes([AllowAny])
def public_services_list(request):
    """Return published services only."""
    qs = Service.objects.select_related("category").filter(
        is_published=True,
        category__is_active=True,
    )
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(PublicServiceSerializer(page, many=True).data)


@extend_schema(responses={200: IntakeQuestionSerializer(many=True)})
@api_view(["GET"])
@permission_classes([AllowAny])
def public_service_intake_questions(request, slug):
    """Return intake questions for a published service."""
    service = (
        Service.objects.prefetch_related("intake_questions")
        .filter(slug=slug, is_published=True, category__is_active=True)
        .first()
    )
    if service is None:
        raise NotFoundError("Service not found.")
    return Response(
        IntakeQuestionSerializer(service.intake_questions.all(), many=True).data,
        status=status.HTTP_200_OK,
    )


@extend_schema(responses={200: PublicPortfolioSerializer(many=True)})
@api_view(["GET"])
@permission_classes([AllowAny])
def public_portfolio_list(request):
    """Return published portfolio projects, optionally filtered by technology slug."""
    qs = PortfolioProject.objects.prefetch_related("technologies", "images").filter(
        is_published=True
    )
    tech_slug = request.query_params.get("technology")
    if tech_slug:
        qs = qs.filter(technologies__slug=tech_slug).distinct()

    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(PublicPortfolioSerializer(page, many=True).data)


@extend_schema(
    request=PublicEnquiryCreateSerializer,
    responses={201: PublicEnquiryResponseSerializer},
)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicEnquiryThrottle])
def public_enquiry_create(request):
    """Submit a public general enquiry with honeypot, consent, UTM capture, and throttling."""
    serializer = PublicEnquiryCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    enquiry = submit_enquiry(
        name=data["name"],
        email=data["email"],
        company=data.get("company", ""),
        subject=data["subject"],
        message=data["message"],
        consent=data["consent"],
        honeypot=data.get("website", ""),
        turnstile_token=data.get("turnstile_token", ""),
        utm_source=data.get("utm_source", ""),
        utm_medium=data.get("utm_medium", ""),
        utm_campaign=data.get("utm_campaign", ""),
        ip_address=_client_ip(request),
    )
    return Response(
        PublicEnquiryResponseSerializer(enquiry).data,
        status=status.HTTP_201_CREATED,
    )


@extend_schema(
    request=GuestRequestCreateSerializer,
    responses={201: ServiceRequestSerializer},
)
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PublicGuestRequestThrottle])
def public_guest_request_create(request):
    """Submit an unverified guest service request and send a 15-minute verification magic link."""
    serializer = GuestRequestCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    req_obj, _ = submit_guest_request(
        guest_name=data["guest_name"],
        guest_email=data["guest_email"],
        title=data["title"],
        description=data["description"],
        consent=data["consent"],
        service_slug=data.get("service_slug"),
        requirements=data.get("requirements", ""),
        budget_range=data.get("budget_range"),
        timeline=data.get("timeline", ""),
        expected_deadline=data.get("expected_deadline"),
        answers=data.get("answers", []),
        honeypot=data.get("website", ""),
        turnstile_token=data.get("turnstile_token", ""),
        ip_address=_client_ip(request),
    )
    return Response(ServiceRequestSerializer(req_obj).data, status=status.HTTP_201_CREATED)
