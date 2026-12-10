"""Account and authentication domain services."""

from __future__ import annotations

import hashlib
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import ClientProfile, EngineerProfile, MagicLinkToken, User
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ConflictError, DomainError, ForbiddenError, ValidationDomainError
from apps.notifications.services import enqueue_email

logger = logging.getLogger(__name__)
MAGIC_LINK_TTL_MINUTES = 15


def create_engineer_account(
    *,
    email: str,
    password: str,
    display_name: str,
) -> User:
    """Provision the single engineer account and its profile atomically."""
    normalized_email = email.strip().lower()
    if not normalized_email:
        raise ValidationDomainError("Email is required.", fields={"email": ["Email is required."]})

    try:
        validate_password(password)
    except DjangoValidationError as exc:
        raise ValidationDomainError(
            "Password does not meet complexity requirements.",
            fields={"password": list(exc.messages)},
        ) from exc

    with transaction.atomic():
        if User.objects.select_for_update().filter(role=User.Role.ENGINEER).exists():
            raise ConflictError(
                "An engineer account already exists. Only one engineer account is permitted.",
                code="ENGINEER_ALREADY_EXISTS",
            )
        if User.objects.filter(email=normalized_email).exists():
            raise ConflictError(
                "A user with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
                fields={"email": ["A user with this email already exists."]},
            )

        user = User.objects.create_superuser(
            email=normalized_email,
            password=password,
        )
        EngineerProfile.objects.create(
            user=user,
            display_name=display_name.strip() or normalized_email,
            contact_email=normalized_email,
        )
        return user


def register_client(
    *,
    email: str,
    full_name: str,
    password: str | None = None,
    company_name: str = "",
) -> User:
    """Register a new client account and ClientProfile."""
    normalized_email = email.strip().lower()
    if User.objects.filter(email=normalized_email).exists():
        raise ConflictError(
            "An account with this email already exists.",
            code="EMAIL_ALREADY_EXISTS",
            fields={"email": ["An account with this email already exists."]},
        )

    if password:
        try:
            validate_password(password)
        except DjangoValidationError as exc:
            raise ValidationDomainError(
                "Please choose a stronger password.",
                fields={"password": list(exc.messages)},
            ) from exc

    with transaction.atomic():
        user = User.objects.create_user(
            email=normalized_email,
            password=password or None,
            role=User.Role.CLIENT,
            is_email_verified=False,
        )
        ClientProfile.objects.create(
            user=user,
            full_name=full_name.strip(),
            company_name=company_name.strip(),
        )
        return user


def authenticate_and_login_user(request, *, email: str, password: str) -> User:
    """Authenticate an active, non-anonymised user and start a Django session."""
    normalized_email = email.strip().lower()
    user = authenticate(request, username=normalized_email, password=password)

    if user is None or not user.is_active or user.anonymised_at is not None:
        raise DomainError(
            "Invalid email or password.",
            code="INVALID_CREDENTIALS",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    login(request, user)
    return user


def logout_user(request) -> None:
    """End the current Django session."""
    logout(request)


def export_client_data(*, client: User, ip_address: str | None = None) -> dict:
    """Export all personal and engagement data belonging to a client (POPIA/GDPR)."""
    if not client.is_client:
        raise ForbiddenError("Only client accounts can request a client data export.")

    from apps.documents.models import Document
    from apps.engagements.models import ServiceRequest
    from apps.notifications.models import Notification
    from apps.projects.models import Project, Visibility
    from apps.proposals.models import Proposal

    profile = getattr(client, "client_profile", None)
    requests_data = list(
        ServiceRequest.objects.filter(client=client).values(
            "public_id", "reference", "title", "status", "budget_range", "timeline", "created_at"
        )
    )
    proposals_data = list(
        Proposal.objects.filter(request__client=client)
        .exclude(status=Proposal.Status.DRAFT)
        .values(
            "public_id",
            "reference",
            "version",
            "title",
            "total_amount",
            "currency",
            "status",
            "valid_until",
        )
    )
    projects_data = list(
        Project.objects.filter(client=client).values(
            "public_id", "reference", "title", "status", "start_date", "due_date", "completed_at"
        )
    )
    documents_data = list(
        Document.objects.filter(
            Q(request__client=client) | Q(project__client=client),
            visibility=Visibility.CLIENT,
        ).values("public_id", "title", "document_type", "created_at")
    )
    notifications_data = list(
        Notification.objects.filter(recipient=client).values(
            "public_id", "event_type", "title", "is_read", "created_at"
        )
    )

    record_audit_log(
        actor=client,
        action="CLIENT_DATA_EXPORTED",
        object_type="User",
        object_id=client.public_id,
        description="Client exported personal and engagement data.",
        ip_address=ip_address,
    )

    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "public_id": str(client.public_id),
            "email": client.email,
            "date_joined": client.date_joined.isoformat(),
            "full_name": profile.full_name if profile else "",
            "company_name": profile.company_name if profile else "",
            "phone": profile.phone if profile else "",
            "address": profile.address if profile else "",
            "timezone": profile.timezone if profile else "Africa/Harare",
        },
        "requests": requests_data,
        "proposals": proposals_data,
        "projects": projects_data,
        "documents": documents_data,
        "notifications": notifications_data,
    }


def anonymise_client_account(
    *,
    client: User,
    actor: User | None = None,
    ip_address: str | None = None,
) -> User:
    """Scrub client PII while preserving business records and append-only audit logs."""
    if not client.is_client:
        raise ForbiddenError("Only client accounts can be anonymised.")

    with transaction.atomic():
        locked = User.objects.select_for_update().get(pk=client.pk)
        locked.email = f"deleted-{locked.public_id}@anonymised.local"
        locked.set_unusable_password()
        locked.is_active = False
        locked.anonymised_at = timezone.now()
        locked.save(update_fields=["email", "password", "is_active", "anonymised_at"])

        profile = ClientProfile.objects.filter(user=locked).first()
        if profile:
            profile.full_name = "Deleted Client"
            profile.company_name = ""
            profile.phone = ""
            profile.address = ""
            profile.save(
                update_fields=["full_name", "company_name", "phone", "address", "updated_at"]
            )

        record_audit_log(
            actor=actor or locked,
            action="CLIENT_ACCOUNT_ANONYMISED",
            object_type="User",
            object_id=locked.public_id,
            description="Client PII scrubbed per deletion request; business records retained.",
            ip_address=ip_address,
        )
        return locked


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue_magic_link(
    *,
    email: str,
    purpose: str = MagicLinkToken.Purpose.LOGIN,
    user: User | None = None,
    target_request_id=None,
    ip_address: str | None = None,
) -> tuple[MagicLinkToken | None, str | None]:
    """Create a 15-minute single-use hashed magic link and queue its security email."""
    normalized_email = email.strip().lower()
    if purpose == MagicLinkToken.Purpose.LOGIN:
        user = (
            user
            or User.objects.filter(
                email=normalized_email,
                role=User.Role.CLIENT,
                is_active=True,
                anonymised_at__isnull=True,
            ).first()
        )
        if user is None:
            # Avoid account enumeration for login requests
            return None, None

    raw_token = secrets.token_urlsafe(32)
    token_obj = MagicLinkToken.objects.create(
        user=user,
        email=normalized_email,
        token_hash=_hash_token(raw_token),
        purpose=purpose,
        target_request_id=target_request_id,
        expires_at=timezone.now() + timedelta(minutes=MAGIC_LINK_TTL_MINUTES),
    )

    frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    magic_url = f"{frontend_url}/auth/magic-link?token={raw_token}"

    subject = (
        "Verify your DevBridge project request"
        if purpose == MagicLinkToken.Purpose.VERIFY_GUEST_REQUEST
        else "Your DevBridge sign-in link"
    )
    enqueue_email(
        recipient_email=normalized_email,
        subject=subject,
        body_text=(
            f"Use this single-use link (valid for {MAGIC_LINK_TTL_MINUTES} minutes) to continue:\n\n"
            f"{magic_url}\n\n"
            "If you did not request this link, you can safely ignore this email."
        ),
        event_type="MAGIC_LINK",
    )

    if getattr(settings, "DEBUG", False):
        logger.info("DEV MAGIC LINK (%s -> %s): %s", purpose, normalized_email, magic_url)

    record_audit_log(
        actor=user,
        action="MAGIC_LINK_ISSUED",
        object_type="MagicLinkToken",
        object_id=token_obj.pk,
        description=f"Magic link ({purpose}) issued for {normalized_email}.",
        ip_address=ip_address,
    )
    return token_obj, raw_token


def consume_magic_link(
    request,
    *,
    raw_token: str,
    ip_address: str | None = None,
) -> tuple[User, str | None]:
    """Validate and consume a single-use magic link, logging the client in."""
    if not raw_token or not raw_token.strip():
        raise ValidationDomainError(
            "Invalid or expired sign-in link.",
            code="INVALID_MAGIC_LINK",
        )

    token_hash = _hash_token(raw_token.strip())

    with transaction.atomic():
        token_obj = (
            MagicLinkToken.objects.select_for_update()
            .select_related("user")
            .filter(token_hash=token_hash)
            .first()
        )
        if token_obj is None or token_obj.is_used or token_obj.is_expired:
            raise ValidationDomainError(
                "This sign-in link is invalid or has expired. Please request a new one.",
                code="INVALID_MAGIC_LINK",
            )

        user = token_obj.user
        target_request_id = (
            str(token_obj.target_request_id) if token_obj.target_request_id else None
        )

        if token_obj.purpose == MagicLinkToken.Purpose.VERIFY_GUEST_REQUEST:
            from apps.engagements.models import ServiceRequest
            from apps.engagements.services import transition_request

            if user is None:
                user = User.objects.filter(email=token_obj.email).first()
            if user is None:
                req_obj = (
                    ServiceRequest.objects.filter(public_id=token_obj.target_request_id).first()
                    if token_obj.target_request_id
                    else None
                )
                guest_name = (req_obj.guest_name if req_obj else "") or token_obj.email.split("@")[
                    0
                ]
                user = register_client(
                    email=token_obj.email,
                    full_name=guest_name,
                    password=None,
                )

            if not user.is_active or user.anonymised_at is not None:
                raise ValidationDomainError(
                    "This account is not active.",
                    code="INVALID_MAGIC_LINK",
                )

            if not user.is_email_verified:
                user.is_email_verified = True
                user.save(update_fields=["is_email_verified"])

            if token_obj.target_request_id:
                req_obj = (
                    ServiceRequest.objects.select_for_update()
                    .filter(public_id=token_obj.target_request_id)
                    .first()
                )
                if req_obj and req_obj.status == ServiceRequest.Status.UNVERIFIED:
                    req_obj.client = user
                    req_obj.save(update_fields=["client", "updated_at"])
                    transition_request(
                        service_request=req_obj,
                        target_status=ServiceRequest.Status.SUBMITTED,
                        actor=user,
                        note="Verified via guest magic link.",
                        allow_system=True,
                        ip_address=ip_address,
                    )
        else:
            if user is None or not user.is_active or user.anonymised_at is not None:
                raise ValidationDomainError(
                    "This sign-in link is no longer valid.",
                    code="INVALID_MAGIC_LINK",
                )
            if not user.is_email_verified:
                user.is_email_verified = True
                user.save(update_fields=["is_email_verified"])

        token_obj.user = user
        token_obj.used_at = timezone.now()
        token_obj.save(update_fields=["user", "used_at"])

        record_audit_log(
            actor=user,
            action="MAGIC_LINK_CONSUMED",
            object_type="MagicLinkToken",
            object_id=token_obj.pk,
            description=f"Magic link ({token_obj.purpose}) consumed by {user.email}.",
            ip_address=ip_address,
        )

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return user, target_request_id


def update_client_profile(*, user: User, data: dict) -> ClientProfile:
    """Update editable fields on the client's ClientProfile."""
    if not user.is_client:
        raise ForbiddenError("Only client profiles can be updated here.")

    profile, _ = ClientProfile.objects.get_or_create(
        user=user,
        defaults={"full_name": user.email.split("@")[0]},
    )
    for field in ("full_name", "company_name", "phone", "address", "timezone"):
        if field in data:
            val = data[field]
            setattr(profile, field, val.strip() if isinstance(val, str) else val)
    profile.save()
    return profile


def invite_client(
    *,
    engineer: User,
    email: str,
    full_name: str,
    company_name: str = "",
    internal_notes: str = "",
    ip_address: str | None = None,
) -> User:
    """Manually invite an offline client via magic link and store optional internal notes."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can invite clients.")

    normalized = email.strip().lower()
    with transaction.atomic():
        user = User.objects.filter(email=normalized).first()
        if user is None:
            user = register_client(
                email=normalized,
                full_name=full_name.strip() or normalized.split("@")[0],
                company_name=company_name.strip(),
                password=None,
            )
        elif not user.is_client:
            raise ConflictError("That email belongs to a non-client account.")

        profile, _ = ClientProfile.objects.get_or_create(
            user=user,
            defaults={"full_name": full_name.strip() or normalized.split("@")[0]},
        )
        if internal_notes.strip():
            profile.internal_notes = internal_notes.strip()
            profile.save(update_fields=["internal_notes", "updated_at"])

        issue_magic_link(
            email=user.email,
            purpose=MagicLinkToken.Purpose.INVITE,
            user=user,
            ip_address=ip_address,
        )
        record_audit_log(
            actor=engineer,
            action="CLIENT_INVITED",
            object_type="User",
            object_id=user.public_id,
            description=f"Engineer invited client {user.email}.",
            ip_address=ip_address,
        )
        return user


def update_client_internal_notes(
    *,
    engineer: User,
    client_user: User,
    internal_notes: str,
) -> ClientProfile:
    """Update engineer-only private notes on a client profile."""
    if not engineer.is_engineer:
        raise ForbiddenError("Only the engineer can edit internal client notes.")

    profile, _ = ClientProfile.objects.get_or_create(
        user=client_user,
        defaults={"full_name": client_user.email.split("@")[0]},
    )
    profile.internal_notes = internal_notes.strip()
    profile.save(update_fields=["internal_notes", "updated_at"])
    return profile
