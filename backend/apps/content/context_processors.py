from django.conf import settings

from apps.accounts.models import EngineerProfile
from apps.content.models import SiteSettings


def site_context(request):
    """Inject singleton SiteSettings, EngineerProfile, and FRONTEND_URL into templates."""
    return {
        "site_settings": SiteSettings.load(),
        "engineer_profile": EngineerProfile.objects.select_related("user").first(),
        "frontend_url": settings.FRONTEND_URL.rstrip("/"),
        "turnstile_site_key": getattr(settings, "TURNSTILE_SITE_KEY", ""),
    }

