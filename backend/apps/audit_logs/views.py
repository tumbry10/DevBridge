from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes

from apps.accounts.permissions import IsEngineer
from apps.audit_logs.models import AuditLog
from apps.audit_logs.serializers import AuditLogSerializer
from apps.core.pagination import StandardPagination


@extend_schema(responses={200: AuditLogSerializer(many=True)})
@api_view(["GET"])
@permission_classes([IsEngineer])
def audit_log_list(request):
    """Read-only paginated audit log viewer for the engineer."""
    qs = AuditLog.objects.select_related("actor").all()

    object_type = request.query_params.get("object_type")
    if object_type:
        qs = qs.filter(object_type=object_type)

    action = request.query_params.get("action")
    if action:
        qs = qs.filter(action=action)

    object_id = request.query_params.get("object_id")
    if object_id:
        qs = qs.filter(object_id=object_id)

    paginator = StandardPagination()
    page = paginator.paginate_queryset(qs, request)
    serializer = AuditLogSerializer(page, many=True)
    return paginator.get_paginated_response(serializer.data)
