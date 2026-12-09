from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer
from apps.core.exceptions import NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.projects.models import Project
from apps.projects.serializers import ProjectSerializer


@extend_schema(responses={200: ProjectSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def project_list(request):
    """List scoped projects with nested milestones and computed progress."""
    qs = scope_for_user(
        Project.objects.select_related("request", "accepted_proposal", "client").prefetch_related(
            "milestones"
        ),
        request.user,
        owner_field="client",
    )
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    serializer = ProjectSerializer(page, many=True)
    return paginator.get_paginated_response(serializer.data)


@extend_schema(responses={200: ProjectSerializer})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def project_detail(request, public_id):
    """Retrieve a single scoped project by UUID."""
    qs = scope_for_user(
        Project.objects.select_related("request", "accepted_proposal", "client").prefetch_related(
            "milestones"
        ),
        request.user,
        owner_field="client",
    )
    project = qs.filter(public_id=public_id).first()
    if project is None:
        raise NotFoundError("Project not found.")
    return Response(ProjectSerializer(project).data, status=status.HTTP_200_OK)

