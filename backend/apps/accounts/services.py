"""Account and authentication domain services."""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import status

from apps.accounts.models import ClientProfile, EngineerProfile, User
from apps.core.exceptions import ConflictError, DomainError, ValidationDomainError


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
