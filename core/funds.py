"""The fund the user is working in. Each fund is a closed space (see core/scoping.py)."""

from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import InvestingEntity

SESSION_KEY = "fund_id"


def ordered_funds():
    return InvestingEntity.objects.order_by("code", "name")


def funds_for(user):
    """The funds a user may open: all of them for an administrator, the assigned ones for the others."""
    if not getattr(user, "is_authenticated", False):
        return InvestingEntity.objects.none()
    qs = ordered_funds()
    return qs if user.is_superuser else qs.filter(members=user)


def choose_fund(request):
    """The fund of this request: the one chosen in the session if allowed, else the first allowed one."""
    allowed = list(funds_for(request.user))
    chosen = request.session.get(SESSION_KEY) if hasattr(request, "session") else None
    fund = next((f for f in allowed if f.pk == chosen), None) or (allowed[0] if allowed else None)
    return fund, allowed


def active_fund(request):
    return getattr(request, "fund", None)


@require_POST
def fund_select(request):
    fund_id = request.POST.get("fund", "")
    if fund_id.isdigit() and funds_for(request.user).filter(pk=int(fund_id)).exists():
        request.session[SESSION_KEY] = int(fund_id)
    target = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        target = "/"
    # Pages of a record (/companies/12/) belong to one fund: after switching, go to the home page.
    if any(target.startswith(p) for p in ("/companies/", "/deals/", "/fund-reports/")) and target.count("/") > 2:
        target = "/"
    return redirect(target)


def fund_company_ids(fund):
    from .models import Company

    return Company.objects.filter(fund=fund).values_list("pk", flat=True)


visible_company_ids = fund_company_ids
