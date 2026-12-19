"""The task engine: one list for what the fund has to do.

Tasks come from people (a waiver to sign, a payment to make) and from the fund's rules. A rule gives each task it
makes a fixed key, so the task is made once and keeps what people decided about it: done or not needed, it never comes
back; snoozed, it comes back on its day. A rule also closes its tasks by itself when what they wait for happens.

Rule in this version: the periodic reports of portfolio companies (one task per company and period)."""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.models import Company, ReportRequest, Task

from .reports import FOLLOW_UP_DAYS, expects_reports, report_key, report_status


def visible(qs=None, today=None):
    """Open tasks that are not snoozed past today."""
    today = today or timezone.localdate()
    qs = Task.objects.all() if qs is None else qs
    return qs.filter(status=Task.Status.OPEN).filter(Q(snoozed_until__isnull=True) | Q(snoozed_until__lte=today))


def close(task, status=Task.Status.DONE, user=None, note=None):
    task.status, task.closed_at, task.closed_by = status, timezone.now(), user
    task.close_note = (note or "")[:1000] or None
    task.snoozed_until = None
    task.save()
    return task


def reopen(task):
    task.status, task.closed_at, task.closed_by, task.close_note, task.snoozed_until = Task.Status.OPEN, None, None, None, None
    task.save()
    return task


def snooze(task, until):
    task.snoozed_until = until
    task.save(update_fields=["snoozed_until"])
    return task


# --- Rule: periodic reports ------------------------------------------------------------------------

def _period_of(task):
    return date.fromisoformat(task.key.rsplit(":", 1)[1])


def sync_reports(today=None, companies=None):
    """Make the task of each company's latest report (once), and close the report tasks whose report has arrived or
    is no longer expected. Safe to run as often as wanted; ``companies`` limits it to some companies."""
    today = today or timezone.localdate()
    portfolio = Company.objects.filter(status=Company.Status.PORTFOLIO)
    if companies is not None:
        portfolio = portfolio.filter(pk__in=[c.pk for c in companies])
    for company in portfolio:
        st = report_status(company, today)
        if st is None or st.state in ("received", "not_expected"):
            continue
        key = report_key(company, st.period_end)
        if Task._base_manager.filter(key=key).exists():
            continue
        sent = st.request.sent_on if st.request else None
        with transaction.atomic():
            Task.objects.create(key=key, rule="report", kind=Task.Kind.REPORT, company=company, fund=company.fund,
                                title=f"{st.label} report from {company.name}", due_on=st.due_on,
                                snoozed_until=sent + timedelta(days=FOLLOW_UP_DAYS) if sent else None)
    open_tasks = Task.objects.filter(rule="report", status=Task.Status.OPEN).select_related("company")
    if companies is not None:
        open_tasks = open_tasks.filter(company__in=[c.pk for c in companies])
    for task in open_tasks:
        company = task.company
        if company is None or not expects_reports(company):
            close(task, Task.Status.NOT_NEEDED, note="The company no longer sends periodic reports.")
            continue
        st = report_status(company, today, _period_of(task))
        if st is None:
            close(task, Task.Status.NOT_NEEDED, note="Not expected: the period ended before our first investment.")
        elif st.state == "received":
            close(task, Task.Status.DONE, note=f"Report received: {st.document.title}" if st.document
                  else "Marked as received.")
        elif task.due_on != st.due_on:                       # the company's days to report were changed
            task.due_on = st.due_on
            task.save(update_fields=["due_on"])


def report_request_for(task):
    return ReportRequest.objects.get_or_create(company=task.company, period_end=_period_of(task))[0]


def mark_report_received(task, user):
    """A report task done by hand: the report of that period counts as received."""
    req = report_request_for(task)
    req.received_on = timezone.localdate()
    req.save()
    return close(task, Task.Status.DONE, user, "Marked as received.")


def sync(today=None, companies=None):
    """Every rule (one for now)."""
    sync_reports(today, companies)
