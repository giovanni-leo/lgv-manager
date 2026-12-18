"""The periodic report requests to portfolio companies."""

from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import permission_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .funds import active_fund, fund_company_ids
from .models import Company, ReportRequest
from .services.reports import (FOLLOW_UP_DAYS, REPORT_DUE_DAYS, portfolio_report_statuses, report_key, report_status,
                               request_text, user_name)


def _back(request, default):
    target = request.POST.get("next") or ""
    if target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure()):
        return redirect(target)
    return redirect(default)


@permission_required("core.view_company", raise_exception=True)
def reports_overview(request):
    today = timezone.localdate()
    fund = active_fund(request)
    ids = set(fund_company_ids(fund)) if fund else None
    rows = portfolio_report_statuses(today, ids)
    return render(request, "app/reports.html", {
        "rows": rows, "fund": fund, "due_days": REPORT_DUE_DAYS, "follow_up_days": FOLLOW_UP_DAYS,
        "nav_section": "reports"})


@permission_required("core.view_company", raise_exception=True)
def _period(request):
    try:
        return date.fromisoformat(request.GET.get("period") or request.POST.get("period") or "")
    except ValueError:
        return None


def report_request(request, company_pk):
    company = get_object_or_404(Company, pk=company_pk)
    status = report_status(company, timezone.localdate(), _period(request))
    if status is None:
        raise Http404("No report is expected from this company for this period.")
    return render(request, "app/report_request.html", {
        "company": company, "st": status, "mail": request_text(status, request.user),
        "nav_section": "reports"})


@require_POST
@permission_required("core.change_company", raise_exception=True)
def report_mark(request, company_pk):
    """Mark the request of the latest period as sent, or the report as received."""
    company = get_object_or_404(Company, pk=company_pk)
    status = report_status(company, timezone.localdate(), _period(request))
    if status is None:
        raise Http404("No report is expected from this company for this period.")
    action = request.POST.get("action")
    req, _ = ReportRequest.objects.get_or_create(company=company, period_end=status.period_end)
    today = timezone.localdate()
    from .services import tasks

    task = tasks.Task.objects.filter(key=report_key(company, status.period_end)).first()
    if action == "sent":
        req.sent_on, req.sent_by = today, request.user
        req.save()
        if task and task.is_open:                     # the task comes back when the answer is late
            tasks.snooze(task, today + timedelta(days=FOLLOW_UP_DAYS))
        messages.success(request, f"{company.name}: request for {status.label} marked as sent on {today:%Y-%m-%d}.")
    elif action == "received":
        req.received_on = today
        req.save()
        if task and task.is_open:
            tasks.close(task, tasks.Task.Status.DONE, request.user, "Marked as received.")
        messages.success(request, f"{company.name}: {status.label} report marked as received.")
    elif action == "reopen":
        req.received_on = None
        req.save()
        if task and not task.is_open:
            tasks.reopen(task)
    else:
        raise PermissionDenied
    return _back(request, "reports")
