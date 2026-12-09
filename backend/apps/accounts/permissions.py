from rest_framework.permissions import BasePermission


class IsEngineer(BasePermission):
    """Allow access only to the active engineer account."""

    message = "Engineer access is required."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_engineer)


class IsClient(BasePermission):
    """Allow access only to active client accounts."""

    message = "Client access is required."

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.is_client)


class IsClientOrEngineer(BasePermission):
    """Allow access to any active authenticated DevBridge user."""

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_client or user.is_engineer)
        )
