"""Root URL configuration for DevBridge."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView

from apps.core.views import health_check
from apps.proposals.views import request_proposals

admin_url = settings.ADMIN_URL_PATH.lstrip("/")
if not admin_url.endswith("/"):
    admin_url = f"{admin_url}/"

urlpatterns = [
    path(admin_url, admin.site.urls),
    path("health/", health_check, name="health-check"),
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="api-schema"),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path(
        "api/v1/requests/<uuid:request_public_id>/proposals/",
        request_proposals,
        name="request-proposals",
    ),
    path("api/v1/requests/", include("apps.engagements.urls")),
    path("api/v1/proposals/", include("apps.proposals.urls")),
    path("api/v1/projects/", include("apps.projects.urls")),
]
