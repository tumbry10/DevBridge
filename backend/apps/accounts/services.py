"""Account and authentication domain services."""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status

from apps.accounts.models import ClientProfile, EngineerProfile, User
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ConflictError, DomainError, ForbiddenError, ValidationDomainError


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
