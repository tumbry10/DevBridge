"""Root URL configuration for DevBridge."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from apps.accounts.views import profile_delete_request, profile_export
from apps.core.views import health_check
from apps.notifications.views import notification_preferences
from apps.projects.views import (
    change_request_accept,
    change_request_decline,
    change_request_send,
    change_request_withdraw,
)
from apps.proposals.views import request_proposals

admin_url = settings.ADMIN_URL_PATH.lstrip("/")
if not admin_url.endswith("/"):
    admin_url = f"{admin_url}/"

urlpatterns = [
    path(admin_url, admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/profile/notifications/", notification_preferences, name="profile-notifications"),
    path("api/v1/profile/export/", profile_export, name="profile-export"),
    path("api/v1/profile/delete-request/", profile_delete_request, name="profile-delete-request"),
    path(
        "api/v1/requests/<uuid:request_public_id>/proposals/",
        request_proposals,
        name="request-proposals",
    ),
    path("api/v1/requests/", include("apps.engagements.urls")),
    path("api/v1/proposals/", include("apps.proposals.urls")),
    path("api/v1/projects/", include("apps.projects.urls")),
    path(
        "api/v1/change-requests/<uuid:public_id>/send/",
        change_request_send,
        name="change-request-send",
    ),
    path(
        "api/v1/change-requests/<uuid:public_id>/accept/",
        change_request_accept,
        name="change-request-accept",
    ),
    path(
        "api/v1/change-requests/<uuid:public_id>/decline/",
        change_request_decline,
        name="change-request-decline",
    ),
    path(
        "api/v1/change-requests/<uuid:public_id>/withdraw/",
        change_request_withdraw,
        name="change-request-withdraw",
    ),
    path("api/v1/documents/", include("apps.documents.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/workspace/audit-logs/", include("apps.audit_logs.urls")),
]
