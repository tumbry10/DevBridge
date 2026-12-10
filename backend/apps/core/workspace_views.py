"""Engineer workspace aggregation views: Today, Pipeline Board, and Operational Reports."""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Count
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.permissions import IsEngineer
from apps.engagements.models import Enquiry, RequestStatusHistory, ServiceRequest
from apps.notifications.models import Notification
from apps.projects.models import ProjectMilestone
from apps.proposals.models import Proposal

PIPELINE_STAGES = [
    ServiceRequest.Status.SUBMITTED,
    ServiceRequest.Status.IN_REVIEW,
    ServiceRequest.Status.AWAITING_CLIENT,
    ServiceRequest.Status.PROPOSAL_SENT,
    ServiceRequest.Status.WON,
    ServiceRequest.Status.LOST,
]


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsEngineer])
def workspace_today(request):
    """Actionable daily cockpit for the engineer."""
    now = timezone.now()
    today = timezone.localdate()
    overdue_cutoff = now - timedelta(hours=48)

    new_requests = [
        {
            "public_id": str(r.public_id),
            "reference": r.reference,
            "title": r.title,
            "client_email": r.client.email if r.client else r.guest_email,
            "created_at": r.created_at.isoformat(),
            "age_days": (now - r.created_at).days,
        }
        for r in ServiceRequest.objects.select_related("client")
        .filter(status=ServiceRequest.Status.SUBMITTED)
        .order_by("created_at")[:15]
    ]

    overdue_requests = [
        {
            "public_id": str(r.public_id),
            "reference": r.reference,
            "title": r.title,
            "status": r.status,
            "updated_at": r.updated_at.isoformat(),
            "age_days": (now - r.updated_at).days,
        }
        for r in ServiceRequest.objects.filter(
            status__in=[ServiceRequest.Status.SUBMITTED, ServiceRequest.Status.IN_REVIEW],
            updated_at__lt=overdue_cutoff,
        ).order_by("updated_at")[:15]
    ]

    open_proposals = [
        {
            "public_id": str(p.public_id),
            "reference": p.reference,
            "title": p.title,
            "total_amount": str(p.total_amount),
            "currency": p.currency,
            "valid_until": p.valid_until.isoformat(),
            "days_since_sent": (now - p.sent_at).days if p.sent_at else 0,
            "days_until_expiry": (p.valid_until - today).days,
        }
        for p in Proposal.objects.filter(status=Proposal.Status.SENT).order_by("valid_until")[:15]
    ]

    due_milestones = [
        {
            "public_id": str(m.public_id),
            "project_public_id": str(m.project.public_id),
            "project_reference": m.project.reference,
            "project_title": m.project.title,
            "title": m.title,
            "status": m.status,
            "due_date": m.due_date.isoformat() if m.due_date else None,
        }
        for m in ProjectMilestone.objects.select_related("project")
        .filter(
            status__in=[
                ProjectMilestone.Status.IN_PROGRESS,
                ProjectMilestone.Status.CHANGES_REQUESTED,
                ProjectMilestone.Status.SUBMITTED_FOR_REVIEW,
            ]
        )
        .order_by("due_date", "id")[:15]
    ]

    return Response(
        {
            "new_requests": new_requests,
            "overdue_requests": overdue_requests,
            "open_proposals": open_proposals,
            "due_milestones": due_milestones,
            "counts": {
                "new_enquiries": Enquiry.objects.filter(status=Enquiry.Status.NEW).count(),
                "unread_notifications": Notification.objects.filter(
                    recipient=request.user, is_read=False
                ).count(),
            },
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsEngineer])
def workspace_pipeline(request):
    """Service requests grouped by pipeline stage with ageing indicators."""
    now = timezone.now()
    requests_qs = ServiceRequest.objects.select_related("client", "client__client_profile").filter(
        status__in=PIPELINE_STAGES
    )

    stages: dict[str, list[dict]] = {stage: [] for stage in PIPELINE_STAGES}
    for req in requests_qs:
        stages[req.status].append(
            {
                "public_id": str(req.public_id),
                "reference": req.reference,
                "title": req.title,
                "client_email": req.client.email if req.client else req.guest_email,
                "client_name": (
                    req.client.client_profile.full_name
                    if req.client and hasattr(req.client, "client_profile")
                    else req.guest_name
                ),
                "budget_range": req.budget_range,
                "budget_range_label": req.get_budget_range_display(),
                "status": req.status,
                "age_days": (now - req.created_at).days,
                "days_in_stage": (now - req.updated_at).days,
                "created_at": req.created_at.isoformat(),
                "updated_at": req.updated_at.isoformat(),
            }
        )

    return Response({"stages": stages}, status=status.HTTP_200_OK)


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([IsEngineer])
def workspace_reports(request):
    """Operational metrics: pipeline counts, proposal win rate, avg response time, UTM sources."""
    pipeline_counts = {
        row["status"]: row["total"]
        for row in ServiceRequest.objects.values("status").annotate(total=Count("id"))
    }

    accepted = Proposal.objects.filter(status=Proposal.Status.ACCEPTED).count()
    declined = Proposal.objects.filter(status=Proposal.Status.DECLINED).count()
    expired = Proposal.objects.filter(status=Proposal.Status.EXPIRED).count()
    decided = accepted + declined + expired
    win_rate = round((accepted / decided) * 100, 1) if decided > 0 else 0.0

    # Average first engineer response time in hours
    response_hours: list[float] = []
    first_engineer_changes = (
        RequestStatusHistory.objects.select_related("request", "changed_by")
        .filter(changed_by__role="ENGINEER")
        .order_by("request_id", "created_at")
    )
    seen_req_ids: set[int] = set()
    for hist in first_engineer_changes:
        if hist.request_id in seen_req_ids:
            continue
        seen_req_ids.add(hist.request_id)
        delta_hours = max(0.0, (hist.created_at - hist.request.created_at).total_seconds() / 3600.0)
        response_hours.append(delta_hours)

    avg_response_hours = (
        round(sum(response_hours) / len(response_hours), 1) if response_hours else 0.0
    )

    utm_sources = [
        {"utm_source": row["utm_source"] or "direct", "count": row["total"]}
        for row in Enquiry.objects.values("utm_source")
        .annotate(total=Count("id"))
        .order_by("-total")
    ]

    return Response(
        {
            "pipeline_counts": pipeline_counts,
            "proposals": {
                "accepted": accepted,
                "declined": declined,
                "expired": expired,
                "win_rate_percent": win_rate,
            },
            "avg_response_hours": avg_response_hours,
            "utm_sources": utm_sources,
        },
        status=status.HTTP_200_OK,
    )

