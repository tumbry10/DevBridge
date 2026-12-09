"""Shared queryset ownership scoping helper."""

from __future__ import annotations

from django.db.models import QuerySet


def scope_for_user(queryset: QuerySet, user, owner_field: str = "client") -> QuerySet:
    """Restrict a queryset to records owned by a client, or return all for the engineer."""
    if not user or not getattr(user, "is_authenticated", False) or not user.is_active:
        return queryset.none()

    if getattr(user, "is_engineer", False):
        return queryset

    if getattr(user, "is_client", False):
        return queryset.filter(**{owner_field: user})

    return queryset.none()
