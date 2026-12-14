from django.conf import settings

from .version import version_number, version_string


def site(request):
    user = getattr(request, "user", None)
    show_funds = bool(user and user.is_authenticated and getattr(user, "is_verified", lambda: False)())
    funds = list(getattr(request, "allowed_funds", [])) if show_funds else []
    return {"funds": funds, "active_fund": getattr(request, "fund", None), "SITE_NAME": settings.SITE_NAME, "USER_MANUAL_URL": settings.USER_MANUAL_URL,
            "ai_enabled": settings.AI_ENABLED, "ENABLE_COMPANY_MERGE": settings.ENABLE_COMPANY_MERGE, "APP_VERSION": version_string(), "APP_VERSION_NUMBER": version_number()}
