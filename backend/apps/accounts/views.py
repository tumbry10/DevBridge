from django.contrib.auth import login
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import CSRFCheck
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import ClientProfile, MagicLinkToken, User
from apps.accounts.permissions import IsClient, IsEngineer
from apps.accounts.serializers import (
    ClientInternalNotesSerializer,
    ClientInviteSerializer,
    ClientProfileSerializer,
    ClientProfileUpdateSerializer,
    LoginSerializer,
    MagicLinkConsumeSerializer,
    MagicLinkRequestSerializer,
    RegisterSerializer,
    UserMeSerializer,
    WorkspaceClientSerializer,
)
from apps.accounts.services import (
    anonymise_client_account,
    authenticate_and_login_user,
    consume_magic_link,
    export_client_data,
    invite_client,
    issue_magic_link,
    logout_user,
    register_client,
    update_client_internal_notes,
    update_client_profile,
)
from apps.accounts.throttles import AuthLoginThrottle, AuthMagicLinkThrottle, AuthRegisterThrottle
from apps.core.exceptions import NotFoundError, ValidationDomainError
from apps.core.pagination import StandardPagination


def _enforce_csrf(request) -> None:
    """Enforce CSRF on anonymous state-changing auth endpoints (register/login)."""
    check = CSRFCheck(lambda req: None)
    check.process_request(request._request)
    reason = check.process_view(request._request, None, (), {})
    if reason:
        raise PermissionDenied(f"CSRF Failed: {reason}")


@extend_schema(responses={200: dict})
@api_view(["GET"])
@permission_classes([AllowAny])
@ensure_csrf_cookie
def csrf_cookie(request):
    """Issue a CSRF cookie for the SPA before unsafe requests."""
    return Response({"detail": "CSRF cookie set."}, status=status.HTTP_200_OK)


@extend_schema(responses={200: UserMeSerializer})
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def me(request):
    """Return the currently authenticated user's profile summary."""
    return Response(UserMeSerializer(request.user).data, status=status.HTTP_200_OK)


@extend_schema(request=RegisterSerializer, responses={201: UserMeSerializer})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthRegisterThrottle])
def register(request):
    """Register a new client account and start an authenticated session."""
    _enforce_csrf(request)
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    user = register_client(
        email=data["email"],
        full_name=data["full_name"],
        company_name=data.get("company_name", ""),
        password=data.get("password") or None,
    )
    login(request, user)
    return Response(UserMeSerializer(user).data, status=status.HTTP_201_CREATED)


@extend_schema(request=LoginSerializer, responses={200: UserMeSerializer})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthLoginThrottle])
def login_view(request):
    """Authenticate an engineer or client with email and password."""
    _enforce_csrf(request)
    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    user = authenticate_and_login_user(
        request,
        email=data["email"],
        password=data["password"],
    )
    return Response(UserMeSerializer(user).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: dict})
@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """Log out the current session."""
    logout_user(request)
    return Response({"detail": "Logged out successfully."}, status=status.HTTP_200_OK)


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@extend_schema(responses={200: dict})
@api_view(["POST"])
@permission_classes([IsClient])
def profile_export(request):
    """Export the authenticated client's personal and engagement data."""
    payload = export_client_data(client=request.user, ip_address=_client_ip(request))
    return Response(payload, status=status.HTTP_200_OK)


@extend_schema(responses={200: dict})
@api_view(["POST"])
@permission_classes([IsClient])
def profile_delete_request(request):
    """Scrub client PII immediately upon explicit confirmation and log out."""
    if request.data.get("confirm") is not True:
        raise ValidationDomainError(
            "Explicit confirmation is required to anonymise your account.",
            fields={"confirm": ['Pass {"confirm": true} to confirm account deletion.']},
        )

    anonymise_client_account(
        client=request.user,
        actor=request.user,
        ip_address=_client_ip(request),
    )
    logout_user(request)
    return Response(
        {"detail": "Your personal data has been anonymised and your account disabled."},
        status=status.HTTP_200_OK,
    )


@extend_schema(request=MagicLinkRequestSerializer, responses={200: dict})
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([AuthMagicLinkThrottle])
def magic_link_request(request):
    """Request a single-use 15-minute client magic sign-in link (generic 200 response)."""
    _enforce_csrf(request)
    serializer = MagicLinkRequestSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    issue_magic_link(
        email=serializer.validated_data["email"],
        purpose=MagicLinkToken.Purpose.LOGIN,
        ip_address=_client_ip(request),
    )
    return Response(
        {
            "detail": "If an active client account exists for that email, a sign-in link has been sent."
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(request=MagicLinkConsumeSerializer, responses={200: dict})
@api_view(["POST"])
@permission_classes([AllowAny])
def magic_link_consume(request):
    """Consume a single-use magic link token and start an authenticated session."""
    _enforce_csrf(request)
    serializer = MagicLinkConsumeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user, target_request_id = consume_magic_link(
        request,
        raw_token=serializer.validated_data["token"],
        ip_address=_client_ip(request),
    )
    return Response(
        {
            "user": UserMeSerializer(user).data,
            "target_request_id": target_request_id,
        },
        status=status.HTTP_200_OK,
    )


@extend_schema(methods=["GET"], responses={200: ClientProfileSerializer})
@extend_schema(
    methods=["PATCH"],
    request=ClientProfileUpdateSerializer,
    responses={200: ClientProfileSerializer},
)
@api_view(["GET", "PATCH"])
@permission_classes([IsClient])
def profile_detail(request):
    """Retrieve or update the authenticated client's profile."""
    if request.method == "GET":
        profile, _ = ClientProfile.objects.get_or_create(
            user=request.user,
            defaults={"full_name": request.user.email.split("@")[0]},
        )
        return Response(ClientProfileSerializer(profile).data, status=status.HTTP_200_OK)

    serializer = ClientProfileUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    updated = update_client_profile(user=request.user, data=serializer.validated_data)
    return Response(ClientProfileSerializer(updated).data, status=status.HTTP_200_OK)


@extend_schema(responses={200: WorkspaceClientSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsEngineer])
def workspace_clients(request):
    """List all client accounts with private internal notes (engineer only)."""
    qs = User.objects.select_related("client_profile").filter(role=User.Role.CLIENT)
    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response(WorkspaceClientSerializer(page, many=True).data)


@extend_schema(request=ClientInviteSerializer, responses={201: WorkspaceClientSerializer})
@api_view(["POST"])
@permission_classes([IsEngineer])
def workspace_client_invite(request):
    """Manually invite a client via magic link (engineer only)."""
    serializer = ClientInviteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    user = invite_client(
        engineer=request.user,
        ip_address=_client_ip(request),
        **serializer.validated_data,
    )
    user = User.objects.select_related("client_profile").get(pk=user.pk)
    return Response(WorkspaceClientSerializer(user).data, status=status.HTTP_201_CREATED)


@extend_schema(request=ClientInternalNotesSerializer, responses={200: WorkspaceClientSerializer})
@api_view(["PATCH"])
@permission_classes([IsEngineer])
def workspace_client_notes(request, public_id):
    """Update engineer-only private internal notes on a client."""
    client_user = (
        User.objects.select_related("client_profile")
        .filter(role=User.Role.CLIENT, public_id=public_id)
        .first()
    )
    if client_user is None:
        raise NotFoundError("Client not found.")

    serializer = ClientInternalNotesSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    update_client_internal_notes(
        engineer=request.user,
        client_user=client_user,
        internal_notes=serializer.validated_data["internal_notes"],
    )
    client_user.refresh_from_db()
    return Response(WorkspaceClientSerializer(client_user).data, status=status.HTTP_200_OK)
