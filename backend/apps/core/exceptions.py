"""Domain exceptions and standardized DRF exception handler."""

from __future__ import annotations

from typing import Any

from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    MethodNotAllowed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    Throttled,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class DomainError(Exception):
    """Base domain exception mapped cleanly to the standard API error envelope."""

    default_code = "DOMAIN_ERROR"
    default_message = "A domain rule was violated."
    status_code = status.HTTP_400_BAD_REQUEST

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        fields: dict[str, list[str]] | None = None,
        status_code: int | None = None,
    ) -> None:
        self.message = message or self.default_message
        self.code = code or self.default_code
        self.fields = fields or {}
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.message)


class ValidationDomainError(DomainError):
    default_code = "VALIDATION_ERROR"
    default_message = "Invalid input."
    status_code = status.HTTP_400_BAD_REQUEST


class ForbiddenError(DomainError):
    default_code = "PERMISSION_DENIED"
    default_message = "You do not have permission to perform this action."
    status_code = status.HTTP_403_FORBIDDEN


class NotFoundError(DomainError):
    default_code = "NOT_FOUND"
    default_message = "The requested resource was not found."
    status_code = status.HTTP_404_NOT_FOUND


class ConflictError(DomainError):
    default_code = "CONFLICT"
    default_message = "The requested operation conflicts with the current state."
    status_code = status.HTTP_409_CONFLICT


def _normalize_fields(data: Any) -> dict[str, list[str]]:
    if not isinstance(data, dict):
        return {}
    normalized: dict[str, list[str]] = {}
    for key, value in data.items():
        if isinstance(value, list):
            normalized[str(key)] = [str(item) for item in value]
        elif isinstance(value, dict):
            normalized[str(key)] = [str(value)]
        else:
            normalized[str(key)] = [str(value)]
    return normalized


def _code_for_exception(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        return "VALIDATION_ERROR"
    if isinstance(exc, (NotAuthenticated, AuthenticationFailed)):
        return "AUTHENTICATION_FAILED"
    if isinstance(exc, PermissionDenied):
        return "PERMISSION_DENIED"
    if isinstance(exc, NotFound):
        return "NOT_FOUND"
    if isinstance(exc, MethodNotAllowed):
        return "METHOD_NOT_ALLOWED"
    if isinstance(exc, Throttled):
        return "THROTTLED"
    if isinstance(exc, APIException):
        return str(getattr(exc, "default_code", "API_ERROR")).upper()
    return "INTERNAL_ERROR"


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Wrap all API errors in {"error": {"code", "message", "fields"}}."""
    if isinstance(exc, DomainError):
        return Response(
            {
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "fields": exc.fields,
                }
            },
            status=exc.status_code,
        )

    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    code = _code_for_exception(exc)
    fields: dict[str, list[str]] = {}
    message = "An error occurred."

    if isinstance(exc, ValidationError):
        if isinstance(response.data, dict):
            non_field = response.data.get("non_field_errors")
            fields = _normalize_fields(response.data)
            if non_field:
                message = str(non_field[0]) if isinstance(non_field, list) else str(non_field)
            else:
                message = "Please correct the highlighted fields."
        elif isinstance(response.data, list) and response.data:
            message = str(response.data[0])
    elif isinstance(response.data, dict) and "detail" in response.data:
        message = str(response.data["detail"])
    elif isinstance(response.data, list) and response.data:
        message = str(response.data[0])

    response.data = {
        "error": {
            "code": code,
            "message": message,
            "fields": fields,
        }
    }
    return response
