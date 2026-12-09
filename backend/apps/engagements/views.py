from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer
from apps.core.exceptions import ForbiddenError, NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.engagements.models import ServiceRequest
from apps.engagements.serializers import ServiceRequestCreateSerializer, ServiceRequestSerializer
from apps.engagements.services import create_service_request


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
        **serializer.validated_data,
    )
    return Response(
        ServiceRequestSerializer(service_request).data,
        status=status.HTTP_201_CREATED,
    )


@extend_schema(responses={200: ServiceRequestSerializer})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def request_detail(request, public_id):
    """Retrieve a single scoped service request by UUID."""
    qs = scope_for_user(
        ServiceRequest.objects.select_related("client", "client__client_profile"),
        request.user,
        owner_field="client",
    )
    service_request = qs.filter(public_id=public_id).first()
    if service_request is None:
        raise NotFoundError("Service request not found.")
    return Response(ServiceRequestSerializer(service_request).data, status=status.HTTP_200_OK)

