"""Admin site: requires an OTP-verified session; menu ordered by daily use."""

from django.conf import settings
from django.utils.translation import gettext_lazy as _
from two_factor.admin import AdminSiteOTPRequiredMixin

# Most used first; models not listed follow in alphabetical order.
MODEL_ORDER = [
    "Company", "Deal", "Investment", "Realization", "Valuation", "CompanyMetric", "Milestone",
    "Interaction", "Document", "DocumentFolder", "Contact", "FundingRound", "CoInvestor", "RoundParticipant", "ShareClass", "ShareEvent", "OptionPool",
    "ConvertibleTerms", "InvestingEntity", "FxRate", "InboundEmail", "Suggestion", "AiJob",
]
APP_ORDER = ["core", "auth", "auditlog", "otp_totp", "otp_static"]


def _rank(order, key):
    return (order.index(key), "") if key in order else (len(order), key)


# The Data menu, by subject instead of by Django application. Tables not listed go under "Other".
GROUPS = [
    (_("Pipeline"), ["Deal", "RoundParticipant", "DealStageHistory"]),
    (_("Companies and people"), ["Company", "Contact", "CoInvestor"]),
    (_("Capital"), ["FundingRound", "FundingRoundInvestor", "Investment", "ConvertibleTerms", "Realization",
                    "Valuation", "ShareClass", "ShareEvent", "OptionPool"]),
    (_("Monitoring"), ["Task", "CompanyMetric", "Milestone", "Interaction", "ReportRequest"]),
    (_("Documents"), ["Document", "DocumentFolder"]),
    (_("Reports"), ["FundReport", "FundReportCompany"]),
    (_("Claude and email"), ["InboundEmail", "Suggestion", "AiJob"]),
    (_("Settings"), ["InvestingEntity", "FxRate", "User", "Group", "LogEntry"]),
]


class OptionalOTPMixin:
    """The Data section asks for the second factor, unless REQUIRE_2FA is switched off (tests only)."""

    def has_permission(self, request):
        if not getattr(settings, "REQUIRE_2FA", True):
            return request.user.is_active and request.user.is_staff
        return super().has_permission(request)


class OrderedMenuMixin:
    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        apps.sort(key=lambda app: _rank(APP_ORDER, app["app_label"]))
        for app in apps:
            if app["app_label"] == "core":
                app["models"].sort(key=lambda m: _rank(MODEL_ORDER, m["object_name"]))
        if app_label is not None:          # the page of one Django application keeps its own list
            return apps
        models = {m["object_name"]: m for app in apps for m in app["models"]}
        grouped, used = [], set()
        for i, (name, names) in enumerate(GROUPS):
            rows = [models[n] for n in names if n in models]
            used.update(n for n in names if n in models)
            if rows:
                grouped.append({"name": name, "app_label": f"group{i}", "app_url": "", "has_module_perms": True,
                                "models": rows})
        rest = [m for n, m in models.items() if n not in used]
        if rest:
            grouped.append({"name": _("Other"), "app_label": "other", "app_url": "", "has_module_perms": True,
                            "models": sorted(rest, key=lambda m: str(m["name"]))})
        return grouped


def patch_admin_site(site):
    if not isinstance(site, AdminSiteOTPRequiredMixin):
        site.__class__ = type(
            "VCAdminSite", (OrderedMenuMixin, OptionalOTPMixin, AdminSiteOTPRequiredMixin, site.__class__), {}
        )
    site.site_header = settings.SITE_NAME
    site.site_title = settings.SITE_NAME
    site.index_title = _("Data")
    return site
