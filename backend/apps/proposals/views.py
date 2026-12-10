from django.http import HttpResponse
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
from apps.proposals.models import Proposal, ProposalTemplate
from apps.proposals.pdf import render_proposal_pdf
from apps.proposals.serializers import (
    ProposalCreateSerializer,
    ProposalDecisionSerializer,
    ProposalExtendSerializer,
    ProposalSerializer,
    ProposalTemplateSerializer,
    ProposalUpdateSerializer,
)
from apps.proposals.services import (
    accept_proposal,
    create_proposal,
    decline_proposal,
    delete_draft_proposal,
    extend_proposal_validity,
    send_proposal,
    update_draft_proposal,
    withdraw_proposal,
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
        ip_address=_client_ip(request),
        **serializer.validated_data,
    )
    return Response(ProposalSerializer(proposal).data, status=status.HTTP_201_CREATED)


@extend_schema(responses={200: ProposalSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def proposal_list(request):
    """List all scoped proposals for the authenticated user (DRAFT hidden from clients)."""
    qs = _scoped_proposals(request.user)
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(ProposalSerializer(page, many=True).data)


@extend_schema(methods=["GET"], responses={200: ProposalSerializer})
@extend_schema(
    methods=["PATCH"], request=ProposalUpdateSerializer, responses={200: ProposalSerializer}
)
@extend_schema(methods=["DELETE"], responses={204: None})
@api_view(["GET", "PATCH", "DELETE"])
@permission_classes([IsClientOrEngineer])
def proposal_detail(request, public_id):
    """Retrieve, edit (Draft only, engineer), or delete (Draft only, engineer) a proposal."""
    proposal = _scoped_proposals(request.user).filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    if request.method == "GET":
        return Response(ProposalSerializer(proposal).data, status=status.HTTP_200_OK)

    if not request.user.is_engineer:
        raise ForbiddenError("Only the engineer can modify or delete proposals.")

    if request.method == "PATCH":
        serializer = ProposalUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = update_draft_proposal(
            engineer=request.user,
            proposal=proposal,
            data=serializer.validated_data,
            ip_address=_client_ip(request),
        )
        updated = (
            Proposal.objects.select_related("request", "request__client")
            .prefetch_related("deliverables", "milestones")
            .get(pk=updated.pk)
        )
        return Response(ProposalSerializer(updated).data, status=status.HTTP_200_OK)

    delete_draft_proposal(
        engineer=request.user,
        proposal=proposal,
        ip_address=_client_ip(request),
    )
    return Response(status=status.HTTP_204_NO_CONTENT)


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

    sent = send_proposal(engineer=request.user, proposal=proposal, ip_address=_client_ip(request))
    return Response(ProposalSerializer(sent).data, status=status.HTTP_200_OK)


@extend_schema(request=ProposalDecisionSerializer, responses={200: ProposalSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def proposal_withdraw(request, public_id):
    """Withdraw a Sent proposal."""
    proposal = Proposal.objects.filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    serializer = ProposalDecisionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    withdrawn = withdraw_proposal(
        engineer=request.user,
        proposal=proposal,
        note=serializer.validated_data.get("comments", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProposalSerializer(withdrawn).data, status=status.HTTP_200_OK)


@extend_schema(request=ProposalExtendSerializer, responses={200: ProposalSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def proposal_extend(request, public_id):
    """Extend valid_until for a Sent or Expired proposal (audited)."""
    proposal = Proposal.objects.filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    serializer = ProposalExtendSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    extended = extend_proposal_validity(
        engineer=request.user,
        proposal=proposal,
        new_valid_until=serializer.validated_data["valid_until"],
        note=serializer.validated_data.get("note", ""),
        ip_address=_client_ip(request),
    )
    return Response(ProposalSerializer(extended).data, status=status.HTTP_200_OK)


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


@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def proposal_pdf(request, public_id):
    """Download a formatted PDF for an authorised proposal (DRAFT hidden from clients)."""
    proposal = _scoped_proposals(request.user).filter(public_id=public_id).first()
    if proposal is None:
        raise NotFoundError("Proposal not found.")

    pdf_bytes = render_proposal_pdf(proposal)
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{proposal.reference}.pdf"'
    response["X-Content-Type-Options"] = "nosniff"
    return response


@extend_schema(methods=["GET"], responses={200: ProposalTemplateSerializer(many=True)})
@extend_schema(
    methods=["POST"],
    request=ProposalTemplateSerializer,
    responses={201: ProposalTemplateSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsEngineer])
def workspace_proposal_templates(request):
    """List or create reusable proposal templates (engineer only)."""
    if request.method == "GET":
        qs = ProposalTemplate.objects.select_related("service").all()
        return Response(ProposalTemplateSerializer(qs, many=True).data, status=status.HTTP_200_OK)

    serializer = ProposalTemplateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    template = serializer.save()
    return Response(ProposalTemplateSerializer(template).data, status=status.HTTP_201_CREATED)


@extend_schema(
    methods=["PATCH"],
    request=ProposalTemplateSerializer,
    responses={200: ProposalTemplateSerializer},
)
@extend_schema(methods=["DELETE"], responses={204: None})
@api_view(["PATCH", "DELETE"])
@permission_classes([IsEngineer])
def workspace_proposal_template_detail(request, pk):
    """Update or delete a proposal template (engineer only)."""
    template = ProposalTemplate.objects.filter(pk=pk).first()
    if template is None:
        raise NotFoundError("Proposal template not found.")

    if request.method == "DELETE":
        template.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    serializer = ProposalTemplateSerializer(template, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    updated = serializer.save()
    return Response(ProposalTemplateSerializer(updated).data, status=status.HTTP_200_OK)
