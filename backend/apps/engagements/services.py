"""Service request domain services, state machine, and scheduled purge."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import date, timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import MagicLinkToken, User
from apps.accounts.services import issue_magic_link
from apps.audit_logs.services import record_audit_log
from apps.content.models import IntakeQuestion, Service
from apps.core.exceptions import ConflictError, ForbiddenError, ValidationDomainError
from apps.core.models import ReferenceCounter
from apps.core.services import generate_reference
from apps.engagements.models import Enquiry, RequestAnswer, RequestStatusHistory, ServiceRequest
from apps.notifications.services import dispatch_notification

S = ServiceRequest.Status

# Allowed transitions & actors per docs/state-machines.md §1
# Actor tokens: "ENGINEER", "CLIENT", "SYSTEM"
REQUEST_TRANSITIONS: dict[str, dict[str, set[str]]] = {
    S.UNVERIFIED: {
        S.SUBMITTED: {"SYSTEM"},
    },
    S.SUBMITTED: {
        S.IN_REVIEW: {"ENGINEER"},
        S.PROPOSAL_SENT: {"SYSTEM"},
        S.CANCELLED: {"CLIENT", "ENGINEER"},
    },
    S.IN_REVIEW: {
        S.AWAITING_CLIENT: {"ENGINEER"},
        S.PROPOSAL_SENT: {"ENGINEER", "SYSTEM"},
        S.NOT_A_FIT: {"ENGINEER"},
        S.CANCELLED: {"CLIENT", "ENGINEER"},
    },
    S.AWAITING_CLIENT: {
        S.IN_REVIEW: {"CLIENT", "ENGINEER"},
        S.PROPOSAL_SENT: {"SYSTEM"},
        S.CANCELLED: {"CLIENT", "ENGINEER"},
        S.CLOSED: {"ENGINEER"},
    },
    S.PROPOSAL_SENT: {
        S.WON: {"SYSTEM"},
        S.LOST: {"SYSTEM"},
        S.IN_REVIEW: {"ENGINEER"},
        S.CANCELLED: {"CLIENT", "ENGINEER"},
    },
    S.WON: {
        S.CLOSED: {"SYSTEM"},
    },
    S.LOST: {
        S.IN_REVIEW: {"ENGINEER"},
        S.CLOSED: {"ENGINEER"},
    },
    S.NOT_A_FIT: {
        S.CLOSED: {"ENGINEER"},
    },
    S.CANCELLED: {
        S.CLOSED: {"ENGINEER"},
    },
    S.CLOSED: {},
}


def _save_intake_answers(service_request: ServiceRequest, answers: list[dict] | None) -> None:
    if not answers:
        return
    question_ids = [a.get("question_id") for a in answers if a.get("question_id")]
    questions_by_id = {q.id: q for q in IntakeQuestion.objects.filter(id__in=question_ids)}
    rows = []
    for item in answers:
        q = questions_by_id.get(item.get("question_id"))
        if q is None:
            continue
        rows.append(
            RequestAnswer(
                request=service_request,
                question=q,
                question_label_snapshot=q.label,
                answer_value=item.get("answer_value", ""),
            )
        )
    if rows:
        RequestAnswer.objects.bulk_create(rows)


def create_service_request(
    *,
    client: User,
    title: str,
    description: str,
    requirements: str = "",
    budget_range: str = ServiceRequest.BudgetRange.NOT_SURE,
    timeline: str = "",
    expected_deadline: date | None = None,
    service_slug: str | None = None,
    answers: list[dict] | None = None,
    ip_address: str | None = None,
) -> ServiceRequest:
    """Create a submitted ServiceRequest with a transactional REQ-YYYY-NNNN reference."""
    if not client.is_client:
        raise ForbiddenError("Only client accounts can submit service requests.")

    service_obj = None
    if service_slug:
        service_obj = Service.objects.filter(slug=service_slug, is_published=True).first()

    with transaction.atomic():
        reference = generate_reference(ReferenceCounter.Prefix.REQUEST)
        service_request = ServiceRequest.objects.create(
            reference=reference,
            client=client,
            service=service_obj,
            title=title.strip(),
            description=description.strip(),
            requirements=requirements.strip(),
            budget_range=budget_range,
            timeline=timeline.strip(),
            expected_deadline=expected_deadline,
            status=ServiceRequest.Status.SUBMITTED,
            is_draft=False,
        )
        _save_intake_answers(service_request, answers)

        RequestStatusHistory.objects.create(
            request=service_request,
            previous_status="",
            new_status=ServiceRequest.Status.SUBMITTED,
            changed_by=client,
            note="Request submitted by client.",
        )

        record_audit_log(
            actor=client,
            action="REQUEST_CREATED",
            object_type="ServiceRequest",
            object_id=service_request.public_id,
            description=f"Service request {reference} submitted.",
            metadata={"reference": reference, "status": ServiceRequest.Status.SUBMITTED},
            ip_address=ip_address,
        )

        dispatch_notification(
            recipient=client,
            event_type="SERVICE_REQUEST_CONFIRMATION",
            title=f"Request {reference} received",
            message=(
                f"Your service request '{service_request.title}' ({reference}) has been received. "
                "We will review it and respond shortly."
            ),
            deep_link=f"/portal/requests/{service_request.public_id}",
            email_subject=f"DevBridge: Request {reference} received",
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="SERVICE_REQUEST_SUBMITTED",
                title=f"New service request: {reference}",
                message=(
                    f"Client {client.email} submitted request {reference}: "
                    f"{service_request.title}."
                ),
                deep_link=f"/workspace/requests/{service_request.public_id}",
                email_subject=f"New service request: {reference} — {service_request.title}",
            )

        return service_request


def transition_request(
    *,
    service_request: ServiceRequest,
    target_status: str,
    actor: User | None = None,
    note: str = "",
    allow_system: bool = False,
    ip_address: str | None = None,
) -> ServiceRequest:
    """Validate and execute a ServiceRequest state transition atomically."""
    with transaction.atomic():
        locked = (
            ServiceRequest.objects.select_for_update()
            .select_related("client")
            .get(pk=service_request.pk)
        )
        previous_status = locked.status

        if previous_status == target_status:
            return locked

        allowed_targets = REQUEST_TRANSITIONS.get(previous_status, {})
        if target_status not in allowed_targets:
            raise ConflictError(
                f"Cannot transition request from {previous_status} to {target_status}.",
                code="INVALID_STATE_TRANSITION",
            )

        allowed_actors = allowed_targets[target_status]
        if allow_system:
            permitted = "SYSTEM" in allowed_actors or (
                actor is not None
                and (
                    (actor.is_engineer and "ENGINEER" in allowed_actors)
                    or (
                        actor.is_client
                        and locked.client_id == actor.id
                        and "CLIENT" in allowed_actors
                    )
                )
            )
        else:
            if actor is None:
                permitted = False
            elif actor.is_engineer:
                permitted = "ENGINEER" in allowed_actors
            elif actor.is_client:
                permitted = locked.client_id == actor.id and "CLIENT" in allowed_actors
            else:
                permitted = False

        if not permitted:
            raise ForbiddenError(
                f"You are not permitted to transition request from {previous_status} to {target_status}."
            )

        locked.status = target_status
        locked.save(update_fields=["status", "updated_at"])

        RequestStatusHistory.objects.create(
            request=locked,
            previous_status=previous_status,
            new_status=target_status,
            changed_by=actor if getattr(actor, "is_authenticated", False) else None,
            note=note.strip(),
        )

        record_audit_log(
            actor=actor,
            action="REQUEST_STATUS_CHANGED",
            object_type="ServiceRequest",
            object_id=locked.public_id,
            description=f"{locked.reference}: {previous_status} -> {target_status}",
            metadata={
                "reference": locked.reference,
                "previous_status": previous_status,
                "new_status": target_status,
                "note": note.strip(),
            },
            ip_address=ip_address,
        )

        _notify_request_transition(locked, target_status, actor, note.strip())
        return locked


def _notify_request_transition(
    service_request: ServiceRequest,
    target_status: str,
    actor: User | None,
    note: str,
) -> None:
    if target_status == S.AWAITING_CLIENT and service_request.client:
        dispatch_notification(
            recipient=service_request.client,
            event_type="REQUEST_CLARIFICATION_NEEDED",
            title=f"More information needed for {service_request.reference}",
            message=note or f"Please review {service_request.reference} and provide clarification.",
            deep_link=f"/portal/requests/{service_request.public_id}",
        )
    elif target_status == S.NOT_A_FIT and service_request.client:
        dispatch_notification(
            recipient=service_request.client,
            event_type="REQUEST_NOT_A_FIT",
            title=f"Update on request {service_request.reference}",
            message=note or f"Unfortunately we are unable to take on {service_request.reference}.",
            deep_link=f"/portal/requests/{service_request.public_id}",
        )
    elif target_status == S.CANCELLED:
        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        recipient = engineer if (actor and actor.is_client) else service_request.client
        if recipient:
            dispatch_notification(
                recipient=recipient,
                event_type="REQUEST_CANCELLED",
                title=f"Request {service_request.reference} cancelled",
                message=note or f"Request {service_request.reference} has been cancelled.",
                deep_link=f"/portal/requests/{service_request.public_id}",
            )


def purge_unverified_requests(*, older_than_days: int = 7) -> int:
    """Hard-delete UNVERIFIED guest requests older than the retention window."""
    cutoff = timezone.now() - timedelta(days=older_than_days)
    stale_qs = ServiceRequest.objects.filter(
        status=ServiceRequest.Status.UNVERIFIED,
        client__isnull=True,
        created_at__lt=cutoff,
    )
    count = stale_qs.count()
    if count > 0:
        stale_qs.delete()
        record_audit_log(
            actor=None,
            action="UNVERIFIED_REQUESTS_PURGED",
            object_type="ServiceRequest",
            object_id="BATCH",
            description=f"Purged {count} unverified guest request(s) older than {older_than_days} days.",
            metadata={"purged_count": count, "older_than_days": older_than_days},
        )
    return count


def verify_turnstile_token(token: str, remote_ip: str | None = None) -> bool:
    """Verify Cloudflare Turnstile token when secret key is configured (no-op locally)."""
    secret = getattr(settings, "TURNSTILE_SECRET_KEY", "") or ""
    if not secret:
        return True
    if not token:
        return False

    payload = urllib.parse.urlencode(
        {"secret": secret, "response": token, "remoteip": remote_ip or ""}
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://challenges.cloudflare.com/turnstile/v0/siteverify",
        data=payload,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return bool(data.get("success"))
    except Exception:
        return False


def submit_enquiry(
    *,
    name: str,
    email: str,
    subject: str,
    message: str,
    consent: bool,
    company: str = "",
    honeypot: str = "",
    turnstile_token: str = "",
    utm_source: str = "",
    utm_medium: str = "",
    utm_campaign: str = "",
    ip_address: str | None = None,
) -> Enquiry:
    """Validate and persist a public general enquiry, notifying the engineer."""
    if (honeypot or "").strip():
        raise ValidationDomainError(
            "Unable to process enquiry.",
            code="SPAM_DETECTED",
            fields={"website": ["Invalid submission."]},
        )

    if not consent:
        raise ValidationDomainError(
            "Consent is required to submit an enquiry.",
            fields={"consent": ["You must agree to be contacted regarding this enquiry."]},
        )

    if not verify_turnstile_token(turnstile_token, ip_address):
        raise ValidationDomainError(
            "Bot verification failed. Please try again.",
            code="TURNSTILE_FAILED",
            fields={"turnstile_token": ["Verification failed."]},
        )

    with transaction.atomic():
        reference = generate_reference(ReferenceCounter.Prefix.ENQUIRY)
        enquiry = Enquiry.objects.create(
            reference=reference,
            name=name.strip(),
            email=email.strip().lower(),
            company=company.strip(),
            subject=subject.strip(),
            message=message.strip(),
            utm_source=utm_source.strip()[:100],
            utm_medium=utm_medium.strip()[:100],
            utm_campaign=utm_campaign.strip()[:100],
            consent_given_at=timezone.now(),
            status=Enquiry.Status.NEW,
        )

        record_audit_log(
            actor=None,
            action="PUBLIC_ENQUIRY_SUBMITTED",
            object_type="Enquiry",
            object_id=enquiry.public_id,
            description=f"Public enquiry {reference} submitted by {enquiry.email}.",
            metadata={"reference": reference, "utm_source": enquiry.utm_source},
            ip_address=ip_address,
        )

        engineer = User.objects.filter(role=User.Role.ENGINEER, is_active=True).first()
        if engineer:
            dispatch_notification(
                recipient=engineer,
                event_type="PUBLIC_ENQUIRY_SUBMITTED",
                title=f"New enquiry {reference}: {enquiry.subject}",
                message=f"From {enquiry.name} ({enquiry.email}):\n\n{enquiry.message}",
                deep_link="/workspace/enquiries",
                email_subject=f"DevBridge Enquiry {reference}: {enquiry.subject}",
            )

        return enquiry


def submit_guest_request(
    *,
    guest_name: str,
    guest_email: str,
    title: str,
    description: str,
    consent: bool,
    service_slug: str | None = None,
    requirements: str = "",
    budget_range: str = ServiceRequest.BudgetRange.NOT_SURE,
    timeline: str = "",
    expected_deadline: date | None = None,
    answers: list[dict] | None = None,
    honeypot: str = "",
    turnstile_token: str = "",
    ip_address: str | None = None,
) -> tuple[ServiceRequest, str | None]:
    """Save an UNVERIFIED guest request and issue a 15-minute verification magic link."""
    if (honeypot or "").strip():
        raise ValidationDomainError(
            "Unable to process request.",
            code="SPAM_DETECTED",
            fields={"website": ["Invalid submission."]},
        )
    if not consent:
        raise ValidationDomainError(
            "Consent is required to submit a project request.",
            fields={"consent": ["You must agree to be contacted regarding this request."]},
        )
    if not verify_turnstile_token(turnstile_token, ip_address):
        raise ValidationDomainError(
            "Bot verification failed. Please try again.",
            code="TURNSTILE_FAILED",
        )

    service_obj = None
    if service_slug:
        service_obj = Service.objects.filter(slug=service_slug, is_published=True).first()

    with transaction.atomic():
        reference = generate_reference(ReferenceCounter.Prefix.REQUEST)
        req_obj = ServiceRequest.objects.create(
            reference=reference,
            client=None,
            guest_email=guest_email.strip().lower(),
            guest_name=guest_name.strip(),
            service=service_obj,
            title=title.strip(),
            description=description.strip(),
            requirements=requirements.strip(),
            budget_range=budget_range,
            timeline=timeline.strip(),
            expected_deadline=expected_deadline,
            status=ServiceRequest.Status.UNVERIFIED,
            is_draft=False,
        )
        _save_intake_answers(req_obj, answers)

        RequestStatusHistory.objects.create(
            request=req_obj,
            previous_status="",
            new_status=ServiceRequest.Status.UNVERIFIED,
            changed_by=None,
            note="Guest request submitted; pending email verification.",
        )

        record_audit_log(
            actor=None,
            action="GUEST_REQUEST_SUBMITTED",
            object_type="ServiceRequest",
            object_id=req_obj.public_id,
            description=f"Guest request {reference} saved as UNVERIFIED.",
            metadata={"reference": reference, "guest_email": req_obj.guest_email},
            ip_address=ip_address,
        )

        _, raw_token = issue_magic_link(
            email=req_obj.guest_email,
            purpose=MagicLinkToken.Purpose.VERIFY_GUEST_REQUEST,
            target_request_id=req_obj.public_id,
            ip_address=ip_address,
        )
        return req_obj, raw_token


def convert_enquiry_to_request(
    *,
    engineer: User,
    enquiry: Enquiry,
    ip_address: str | None = None,
) -> tuple[Enquiry, ServiceRequest]:
    """Convert an Enquiry into a client invite (magic link) + pre-filled request."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can convert enquiries.")

    from apps.accounts.services import register_client

    with transaction.atomic():
        locked_enquiry = Enquiry.objects.select_for_update().get(pk=enquiry.pk)
        if locked_enquiry.status == Enquiry.Status.CONVERTED or locked_enquiry.converted_request_id:
            raise ConflictError(
                "This enquiry has already been converted into a service request.",
                code="ENQUIRY_ALREADY_CONVERTED",
            )

        client_user = User.objects.filter(email=locked_enquiry.email).first()
        if client_user is None:
            client_user = register_client(
                email=locked_enquiry.email,
                full_name=locked_enquiry.name,
                company_name=locked_enquiry.company,
                password=None,
            )

        reference = generate_reference(ReferenceCounter.Prefix.REQUEST)
        req_obj = ServiceRequest.objects.create(
            reference=reference,
            client=client_user,
            title=locked_enquiry.subject,
            description=locked_enquiry.message,
            status=ServiceRequest.Status.SUBMITTED,
            is_draft=True,
        )

        RequestStatusHistory.objects.create(
            request=req_obj,
            previous_status="",
            new_status=ServiceRequest.Status.SUBMITTED,
            changed_by=engineer,
            note=f"Converted from enquiry {locked_enquiry.reference}.",
        )

        locked_enquiry.status = Enquiry.Status.CONVERTED
        locked_enquiry.converted_request = req_obj
        locked_enquiry.save(update_fields=["status", "converted_request"])

        issue_magic_link(
            email=client_user.email,
            purpose=MagicLinkToken.Purpose.INVITE,
            user=client_user,
            target_request_id=req_obj.public_id,
            ip_address=ip_address,
        )

        record_audit_log(
            actor=engineer,
            action="ENQUIRY_CONVERTED",
            object_type="Enquiry",
            object_id=locked_enquiry.public_id,
            description=f"Enquiry {locked_enquiry.reference} converted to request {reference}.",
            metadata={"request_public_id": str(req_obj.public_id), "request_reference": reference},
            ip_address=ip_address,
        )
        return locked_enquiry, req_obj
