"""Project domain services."""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.projects.models import Project, ProjectMilestone


def create_project_from_proposal(proposal) -> Project:
    """Create a Project and copy ProposalMilestones inside an existing atomic lock."""
    today = timezone.localdate()
    due_date = today + timedelta(days=proposal.estimated_days) if proposal.estimated_days else None

    project = Project.objects.create(
        reference=generate_reference(ReferenceCounter.Prefix.PROJECT),
        request=proposal.request,
        accepted_proposal=proposal,
        client=proposal.request.client,
        title=proposal.title,
        description=proposal.scope,
        status=Project.Status.PLANNING,
        start_date=today,
        due_date=due_date,
    )

    proposal_milestones = list(proposal.milestones.all().order_by("sort_order", "id"))
    if proposal_milestones:
        ProjectMilestone.objects.bulk_create(
            [
                ProjectMilestone(
                    project=project,
                    title=pm.title,
                    description=pm.description,
                    amount=pm.amount,
                    status=ProjectMilestone.Status.NOT_STARTED,
                    sort_order=pm.sort_order,
                )
                for pm in proposal_milestones
            ]
        )

    return project
