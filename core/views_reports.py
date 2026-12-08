"""Champion of a company and the periodic report requests."""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .funds import active_fund, fund_company_ids
from .models import Company, ReportRequest
from .services.reports import (FOLLOW_UP_DAYS, REPORT_DUE_DAYS, portfolio_report_statuses, report_status,
                               request_text, user_name)


def _back(request, default):
    target = request.POST.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return redirect(target)
    return redirect(default)


def colleagues():
    return get_user_model().objects.filter(is_active=True).order_by("first_name", "last_name", "username")


@permission_required("core.view_company", raise_exception=True)
def reports_overview(request):
    today = timezone.localdate()
    fund = active_fund(request)
    ids = set(fund_company_ids(fund)) if fund else None
    rows = portfolio_report_statuses(today, ids)
    mine = [r for r in rows if r.company.champion_id == request.user.pk]
    return render(request, "app/reports.html", {
        "rows": rows, "mine": mine, "fund": fund, "due_days": REPORT_DUE_DAYS, "follow_up_days": FOLLOW_UP_DAYS,
        "no_champion": [r for r in rows if r.company.champion_id is None],
        "nav_section": "reports"})


@permission_required("core.view_company", raise_exception=True)
def report_request(request, company_pk):
    company = get_object_or_404(Company, pk=company_pk)
    status = report_status(company, timezone.localdate())
    return render(request, "app/report_request.html", {
        "company": company, "st": status, "mail": request_text(status, company.champion or request.user),
        "is_champion": company.champion_id == request.user.pk, "nav_section": "reports"})


@require_POST
@permission_required("core.change_company", raise_exception=True)
def report_mark(request, company_pk):
    """Mark the request of the latest period as sent, or the report as received."""
    company = get_object_or_404(Company, pk=company_pk)
    status = report_status(company, timezone.localdate())
    action = request.POST.get("action")
    req, _ = ReportRequest.objects.get_or_create(company=company, period_end=status.period_end)
    today = timezone.localdate()
    if action == "sent":
        req.sent_on, req.sent_by = today, request.user
        req.save()
        messages.success(request, f"{company.name}: request for {status.label} marked as sent on {today:%Y-%m-%d}.")
    elif action == "received":
        req.received_on = today
        req.save()
        messages.success(request, f"{company.name}: {status.label} report marked as received.")
    elif action == "reopen":
        req.received_on = None
        req.save()
    else:
        raise PermissionDenied
    return _back(request, "reports")


@require_POST
@permission_required("core.change_company", raise_exception=True)
def set_champion(request, company_pk):
    company = get_object_or_404(Company, pk=company_pk)
    value = request.POST.get("champion") or ""
    company.champion = get_object_or_404(colleagues(), pk=value) if value else None
    company.save(update_fields=["champion", "updated_at"])
    messages.success(request, f"{company.name}: champion " + (user_name(company.champion) or "removed") + ".")
    return _back(request, company.get_absolute_url() if hasattr(company, "get_absolute_url")
                 else f"/companies/{company.pk}/")
