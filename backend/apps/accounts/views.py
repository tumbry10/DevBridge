from django.contrib.auth import login
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.authentication import CSRFCheck
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.accounts.serializers import LoginSerializer, RegisterSerializer, UserMeSerializer
from apps.accounts.services import authenticate_and_login_user, logout_user, register_client
from apps.accounts.throttles import AuthLoginThrottle, AuthRegisterThrottle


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
