from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer, IsEngineer
from apps.core.exceptions import ForbiddenError, NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.engagements.models import Enquiry, ServiceRequest
from apps.engagements.serializers import (
    ServiceRequestCreateSerializer,
    ServiceRequestDetailSerializer,
    ServiceRequestSerializer,
    ServiceRequestTransitionSerializer,
    WorkspaceEnquirySerializer,
)
from apps.engagements.services import (
    convert_enquiry_to_request,
    create_service_request,
    transition_request,
)


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@extend_schema(
    methods=["GET"],
    responses={200: ServiceRequestSerializer(many=True)},
)
@extend_schema(
    methods=["POST"],
    request=ServiceRequestCreateSerializer,
    responses={201: ServiceRequestSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def request_list_create(request):
    """List scoped service requests or create a new client service request."""
    if request.method == "GET":
        qs = scope_for_user(
            ServiceRequest.objects.select_related("client", "client__client_profile"),
            request.user,
            owner_field="client",
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = ServiceRequestSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    if not request.user.is_client:
        raise ForbiddenError("Only client accounts can submit service requests.")

    serializer = ServiceRequestCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    service_request = create_service_request(
        client=request.user,
        ip_address=_client_ip(request),
        **serializer.validated_data,
    )
    return Response(
        ServiceRequestSerializer(service_request).data,
        status=status.HTTP_201_CREATED,
    )


@extend_schema(responses={200: ServiceRequestDetailSerializer})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def request_detail(request, public_id):
    """Retrieve a single scoped service request with status history by UUID."""
    qs = scope_for_user(
        ServiceRequest.objects.select_related("client", "client__client_profile").prefetch_related(
            "status_history", "status_history__changed_by"
        ),
        request.user,
        owner_field="client",
    )
    service_request = qs.filter(public_id=public_id).first()
    if service_request is None:
        raise NotFoundError("Service request not found.")
    return Response(
        ServiceRequestDetailSerializer(service_request).data,
        status=status.HTTP_200_OK,
    )


@extend_schema(
    request=ServiceRequestTransitionSerializer,
    responses={200: ServiceRequestDetailSerializer},
)
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def request_transition(request, public_id):
    """Execute an explicit ServiceRequest state transition."""
    qs = scope_for_user(
        ServiceRequest.objects.select_related("client", "client__client_profile"),
        request.user,
        owner_field="client",
    )
    service_request = qs.filter(public_id=public_id).first()
    if service_request is None:
        raise NotFoundError("Service request not found.")

    serializer = ServiceRequestTransitionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = transition_request(
        service_request=service_request,
        target_status=serializer.validated_data["target_status"],
        actor=request.user,
        note=serializer.validated_data.get("note", ""),
        ip_address=_client_ip(request),
    )
    updated = (
        ServiceRequest.objects.select_related("client", "client__client_profile")
        .prefetch_related("status_history", "status_history__changed_by")
        .get(pk=updated.pk)
    )
    return Response(ServiceRequestDetailSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: WorkspaceEnquirySerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsEngineer])
def workspace_enquiries(request):
    """List public enquiries for the engineer workspace."""
    qs = Enquiry.objects.select_related("converted_request").all()
    status_filter = request.query_params.get("status")
    if status_filter:
        qs = qs.filter(status=status_filter)

    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(WorkspaceEnquirySerializer(page, many=True).data)


@extend_schema(responses={200: dict})
@api_view(["POST"])
@permission_classes([IsEngineer])
def workspace_enquiry_convert(request, public_id):
    """Convert an enquiry into a client magic-link invite + pre-filled request."""
    enquiry = Enquiry.objects.filter(public_id=public_id).first()
    if enquiry is None:
        raise NotFoundError("Enquiry not found.")

    converted_enq, req_obj = convert_enquiry_to_request(
        engineer=request.user,
        enquiry=enquiry,
        ip_address=_client_ip(request),
    )
    return Response(
        {
            "enquiry": WorkspaceEnquirySerializer(converted_enq).data,
            "request": ServiceRequestSerializer(req_obj).data,
        },
        status=status.HTTP_200_OK,
    )
