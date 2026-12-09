"""Append-only audit logging service."""

from __future__ import annotations

from typing import Any

from apps.audit_logs.models import AuditLog


def record_audit_log(
    *,
    action: str,
    object_type: str,
    object_id: Any,
    actor=None,
    description: str = "",
    metadata: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Append an immutable entry to the AuditLog table."""
    resolved_actor = actor if getattr(actor, "is_authenticated", False) else None
    return AuditLog.objects.create(
        actor=resolved_actor,
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        description=description,
        metadata=metadata or {},
        ip_address=ip_address,
    )
