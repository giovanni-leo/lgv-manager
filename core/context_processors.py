from django.conf import settings

from .version import version_number, version_string


def signed_in(user):
    """Logged in, and past the second factor unless REQUIRE_2FA is switched off (tests only)."""
    if not (user and user.is_authenticated):
        return False
    return not getattr(settings, "REQUIRE_2FA", True) or getattr(user, "is_verified", lambda: False)()


def site(request):
    user = getattr(request, "user", None)
    show_funds = signed_in(user)
    funds = list(getattr(request, "allowed_funds", [])) if show_funds else []
    return {"signed_in": show_funds, "funds": funds, "active_fund": getattr(request, "fund", None), "SITE_NAME": settings.SITE_NAME, "USER_MANUAL_URL": settings.USER_MANUAL_URL,
            "ai_enabled": settings.AI_ENABLED, "ENABLE_COMPANY_MERGE": settings.ENABLE_COMPANY_MERGE, "APP_VERSION": version_string(), "APP_VERSION_NUMBER": version_number()}
