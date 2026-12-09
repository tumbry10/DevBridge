from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClient, IsClientOrEngineer, IsEngineer
from apps.core.exceptions import ForbiddenError, NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.projects.models import (
    ChangeRequest,
    Project,
    ProjectMilestone,
    ProjectUpdate,
    Task,
    Visibility,
)
from apps.projects.serializers import (
    ChangeRequestCreateSerializer,
    ChangeRequestSerializer,
    MilestoneDecisionSerializer,
    ProjectCompleteSerializer,
    ProjectMilestoneSerializer,
    ProjectSerializer,
    ProjectTransitionSerializer,
    ProjectUpdateCreateSerializer,
    ProjectUpdateSerializer,
    TaskCreateSerializer,
    TaskSerializer,
    TaskUpdateSerializer,
)
from apps.projects.services import (
    accept_change_request,
    approve_milestone,
    create_change_request,
    create_project_update,
    create_task,
    decline_change_request,
    request_milestone_changes,
    send_change_request,
    start_milestone,
    submit_milestone,
    transition_project,
    update_task,
    withdraw_change_request,
)


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _get_scoped_project(user, public_id) -> Project:
    qs = scope_for_user(
        Project.objects.select_related("request", "accepted_proposal", "client").prefetch_related(
            "milestones"
        ),
        user,
        owner_field="client",
    )
    project = qs.filter(public_id=public_id).first()
    if project is None:
        raise NotFoundError("Project not found.")
    return project


@extend_schema(responses={200: ProjectSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def project_list(request):
    qs = scope_for_user(
        Project.objects.select_related("request", "accepted_proposal", "client").prefetch_related(
            "milestones"
        ),
        request.user,
        owner_field="client",
    )
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(ProjectSerializer(page, many=True).data)


@extend_schema(responses={200: ProjectSerializer})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def project_detail(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    return Response(ProjectSerializer(project).data, status=status.HTTP_200_OK)


@extend_schema(request=ProjectTransitionSerializer, responses={200: ProjectSerializer})
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def project_transition(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    serializer = ProjectTransitionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = transition_project(
        project=project,
        target_status=serializer.validated_data["target_status"],
        actor=request.user,
        note=serializer.validated_data.get("note", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProjectSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(request=ProjectCompleteSerializer, responses={200: ProjectSerializer})
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def project_complete(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    serializer = ProjectCompleteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = transition_project(
        project=project,
        target_status=Project.Status.COMPLETED,
        actor=request.user,
        note=serializer.validated_data.get("note", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProjectSerializer(updated).data, status=status.HTTP_200_OK)


def _get_scoped_milestone(user, project_public_id, milestone_public_id) -> ProjectMilestone:
    project = _get_scoped_project(user, project_public_id)
    milestone = project.milestones.filter(public_id=milestone_public_id).first()
    if milestone is None:
        raise NotFoundError("Milestone not found.")
    return milestone


@extend_schema(responses={200: ProjectMilestoneSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def milestone_start(request, public_id, milestone_public_id):
    milestone = _get_scoped_milestone(request.user, public_id, milestone_public_id)
    updated = start_milestone(
        engineer=request.user, milestone=milestone, ip_address=_client_ip(request)
    )
    return Response(ProjectMilestoneSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: ProjectMilestoneSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def milestone_submit(request, public_id, milestone_public_id):
    milestone = _get_scoped_milestone(request.user, public_id, milestone_public_id)
    updated = submit_milestone(
        engineer=request.user, milestone=milestone, ip_address=_client_ip(request)
    )
    return Response(ProjectMilestoneSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(request=MilestoneDecisionSerializer, responses={200: ProjectMilestoneSerializer})
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
def milestone_approve(request, public_id, milestone_public_id):
    milestone = _get_scoped_milestone(request.user, public_id, milestone_public_id)
    serializer = MilestoneDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = approve_milestone(
        actor=request.user,
        milestone=milestone,
        comment=serializer.validated_data.get("comment", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProjectMilestoneSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(request=MilestoneDecisionSerializer, responses={200: ProjectMilestoneSerializer})
@api_view(["POST"])
@permission_classes([IsClient])
def milestone_request_changes(request, public_id, milestone_public_id):
    milestone = _get_scoped_milestone(request.user, public_id, milestone_public_id)
    serializer = MilestoneDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = request_milestone_changes(
        client=request.user,
        milestone=milestone,
        comment=serializer.validated_data.get("comment", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProjectMilestoneSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(methods=["GET"], responses={200: TaskSerializer(many=True)})
@extend_schema(methods=["POST"], request=TaskCreateSerializer, responses={201: TaskSerializer})
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def project_tasks(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    if request.method == "GET":
        qs = Task.objects.select_related("milestone").filter(project=project)
        if request.user.is_client:
            qs = qs.filter(visibility=Visibility.CLIENT)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(TaskSerializer(page, many=True).data)

    if not request.user.is_engineer:
        raise ForbiddenError("Only the engineer can create tasks.")

    serializer = TaskCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    milestone = None
    if data.get("milestone_public_id"):
        milestone = project.milestones.filter(public_id=data["milestone_public_id"]).first()
        if milestone is None:
            raise NotFoundError("Milestone not found on this project.")

    task = create_task(
        engineer=request.user,
        project=project,
        title=data["title"],
        description=data.get("description", ""),
        milestone=milestone,
        priority=data.get("priority", Task.Priority.MEDIUM),
        visibility=data.get("visibility", Visibility.INTERNAL),
        due_date=data.get("due_date"),
    )
    return Response(TaskSerializer(task).data, status=status.HTTP_201_CREATED)


@extend_schema(request=TaskUpdateSerializer, responses={200: TaskSerializer})
@api_view(["PATCH"])
@permission_classes([IsEngineer])
def project_task_detail(request, public_id, task_public_id):
    project = _get_scoped_project(request.user, public_id)
    task = Task.objects.filter(project=project, public_id=task_public_id).first()
    if task is None:
        raise NotFoundError("Task not found.")
    serializer = TaskUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = update_task(engineer=request.user, task=task, data=serializer.validated_data)
    return Response(TaskSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(methods=["GET"], responses={200: ProjectUpdateSerializer(many=True)})
@extend_schema(
    methods=["POST"],
    request=ProjectUpdateCreateSerializer,
    responses={201: ProjectUpdateSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def project_updates(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    if request.method == "GET":
        qs = ProjectUpdate.objects.select_related("author").filter(project=project)
        if request.user.is_client:
            qs = qs.filter(visibility=Visibility.CLIENT)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(ProjectUpdateSerializer(page, many=True).data)

    if not request.user.is_engineer:
        raise ForbiddenError("Only the engineer can post project updates.")

    serializer = ProjectUpdateCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update = create_project_update(
        engineer=request.user,
        project=project,
        **serializer.validated_data,
    )
    return Response(ProjectUpdateSerializer(update).data, status=status.HTTP_201_CREATED)


@extend_schema(methods=["GET"], responses={200: ChangeRequestSerializer(many=True)})
@extend_schema(
    methods=["POST"],
    request=ChangeRequestCreateSerializer,
    responses={201: ChangeRequestSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def project_change_requests(request, public_id):
    project = _get_scoped_project(request.user, public_id)
    if request.method == "GET":
        qs = ChangeRequest.objects.filter(project=project)
        if request.user.is_client:
            qs = qs.exclude(status=ChangeRequest.Status.DRAFT)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(ChangeRequestSerializer(page, many=True).data)

    if not request.user.is_engineer:
        raise ForbiddenError("Only the engineer can create change requests.")

    serializer = ChangeRequestCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    cr = create_change_request(
        engineer=request.user,
        project=project,
        ip_address=_client_ip(request),
        **serializer.validated_data,
    )
    return Response(ChangeRequestSerializer(cr).data, status=status.HTTP_201_CREATED)


def _get_scoped_cr(user, public_id) -> ChangeRequest:
    qs = scope_for_user(
        ChangeRequest.objects.select_related("project", "project__client"),
        user,
        owner_field="project__client",
    )
    if user.is_client:
        qs = qs.exclude(status=ChangeRequest.Status.DRAFT)
    cr = qs.filter(public_id=public_id).first()
    if cr is None:
        raise NotFoundError("Change request not found.")
    return cr


@extend_schema(responses={200: ChangeRequestSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def change_request_send(request, public_id):
    cr = _get_scoped_cr(request.user, public_id)
    updated = send_change_request(
        engineer=request.user, change_request=cr, ip_address=_client_ip(request)
    )
    return Response(ChangeRequestSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: ChangeRequestSerializer})
@api_view(["POST"])
@permission_classes([IsClient])
def change_request_accept(request, public_id):
    cr = _get_scoped_cr(request.user, public_id)
    updated = accept_change_request(
        client=request.user, change_request=cr, ip_address=_client_ip(request)
    )
    return Response(ChangeRequestSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: ChangeRequestSerializer})
@api_view(["POST"])
@permission_classes([IsClient])
def change_request_decline(request, public_id):
    cr = _get_scoped_cr(request.user, public_id)
    updated = decline_change_request(
        client=request.user, change_request=cr, ip_address=_client_ip(request)
    )
    return Response(ChangeRequestSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: ChangeRequestSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def change_request_withdraw(request, public_id):
    cr = _get_scoped_cr(request.user, public_id)
    updated = withdraw_change_request(
        engineer=request.user, change_request=cr, ip_address=_client_ip(request)
    )
    return Response(ChangeRequestSerializer(updated).data, status=status.HTTP_200_OK)
