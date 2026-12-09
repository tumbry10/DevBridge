from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsClient, IsClientOrEngineer, IsEngineer
from apps.core.exceptions import ForbiddenError, NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.engagements.models import ServiceRequest
from apps.projects.serializers import ProjectSerializer
from apps.proposals.models import Proposal
from apps.proposals.serializers import (
    ProposalCreateSerializer,
    ProposalDecisionSerializer,
    ProposalSerializer,
)
from apps.proposals.services import (
    accept_proposal,
    create_proposal,
    decline_proposal,
    send_proposal,
)


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _scoped_proposals(user):
    qs = scope_for_user(
        Proposal.objects.select_related("request", "request__client").prefetch_related(
            "deliverables", "milestones"
        ),
        user,
        owner_field="request__client",
    )
    if user.is_client:
        qs = qs.exclude(status=Proposal.Status.DRAFT)
    return qs


@extend_schema(
    methods=["GET"],
    responses={200: ProposalSerializer(many=True)},
)
@extend_schema(
    methods=["POST"],
    request=ProposalCreateSerializer,
    responses={201: ProposalSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
def request_proposals(request, request_public_id):
    """List proposals for a service request or create a Draft proposal (engineer only)."""
    scoped_requests = scope_for_user(
        ServiceRequest.objects.all(),
        request.user,
        owner_field="client",
    )
    service_request = scoped_requests.filter(public_id=request_public_id).first()
    if service_request is None:
        raise NotFoundError("Service request not found.")

    if request.method == "GET":
        qs = _scoped_proposals(request.user).filter(request=service_request)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        serializer = ProposalSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    if not request.user.is_engineer:
        raise ForbiddenError("Only the engineer can create proposals.")

    serializer = ProposalCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    proposal = create_proposal(
        engineer=request.user,
        service_request=service_request,
        **serializer.validated_data,
    )
    return Response(ProposalSerializer(proposal).data, status=status.HTTP_201_CREATED)


@extend_schema(responses={200: ProposalSerializer})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def proposal_detail(request, public_id):
    """Retrieve a single scoped proposal (Draft hidden from clients)."""
    proposal = _scoped_proposals(request.user).filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")
    return Response(ProposalSerializer(proposal).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: ProposalSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def proposal_send(request, public_id):
    """Send a Draft proposal to the client."""
    proposal = (
        Proposal.objects.select_related("request", "request__client")
        .prefetch_related("deliverables", "milestones")
        .filter(public_id=public_id)
        .first()
    )
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    sent = send_proposal(engineer=request.user, proposal=proposal)
    return Response(ProposalSerializer(sent).data, status=status.HTTP_200_OK)


@extend_schema(request=ProposalDecisionSerializer, responses={200: dict})
@api_view(["POST"])
@permission_classes([IsClient])
def proposal_accept(request, public_id):
    """Accept a Sent proposal and atomically create its Project (idempotent)."""
    proposal = _scoped_proposals(request.user).filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    serializer = ProposalDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    accepted_proposal, project, created = accept_proposal(
        client=request.user,
        proposal=proposal,
        comments=serializer.validated_data.get("comments", ""),
        ip_address=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )
    project = (
        type(project)
        .objects.select_related("request", "accepted_proposal", "client")
        .prefetch_related("milestones")
        .get(pk=project.pk)
    )
    return Response(
        {
            "proposal": ProposalSerializer(accepted_proposal).data,
            "project": ProjectSerializer(project).data,
            "created": created,
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(request=ProposalDecisionSerializer, responses={200: ProposalSerializer})
@api_view(["POST"])
@permission_classes([IsClient])
def proposal_decline(request, public_id):
    """Decline a Sent proposal."""
    proposal = _scoped_proposals(request.user).filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    serializer = ProposalDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    declined = decline_proposal(
        client=request.user,
        proposal=proposal,
        comments=serializer.validated_data.get("comments", ""),
        ip_address=_client_ip(request),
        user_agent=request.META.get("HTTP_USER_AGENT", ""),
    )
    return Response(ProposalSerializer(declined).data, status=status.HTTP_200_OK)

