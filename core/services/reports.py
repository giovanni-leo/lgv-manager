"""Periodic reports from portfolio companies: what is due, what is missing, and the request to send.

Each company reports at the end of every period (quarterly unless its reporting frequency says otherwise, or not at
all) and has its own number of days to send the report (30 by default). Periods that ended before our first
investment are not asked for. The app prepares the request; one of us sends
it from their own mailbox and marks it as sent. A report counts as received when a report document dated on
or after the period end is in the app (or was uploaded after it), or when someone marks it received by hand.
"""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import quote

from django.db.models import Q

from core.models import Company, Document, ReportRequest

from .people import role_rank

REPORT_DUE_DAYS = 30
FOLLOW_UP_DAYS = 14
RECEIVED_CATEGORIES = ["investor_report", "financials", "board_material"]
MONTHS_PER_PERIOD = {"monthly": 1, "quarterly": 3, "semiannual": 6, "annual": 12}


def _month_end(year, month):
    return date(year, month, calendar.monthrange(year, month)[1])


def last_period_end(today, frequency=None):
    """The last day of the latest period that ended before ``today``."""
    step = MONTHS_PER_PERIOD.get(frequency or "quarterly", 3)
    year, month = today.year, today.month - 1          # periods end on month ends; the current month is open
    if month == 0:
        year, month = year - 1, 12
    while month % step:
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return _month_end(year, month)


def period_label(period_end, frequency=None):
    step = MONTHS_PER_PERIOD.get(frequency or "quarterly", 3)
    if step == 3:
        return f"Q{(period_end.month - 1) // 3 + 1} {period_end.year}"
    if step == 6:
        return f"H{1 if period_end.month <= 6 else 2} {period_end.year}"
    if step == 12:
        return f"FY {period_end.year}"
    return period_end.strftime("%Y-%m")


@dataclass
class ReportStatus:
    company: Company
    period_end: date
    label: str
    due_on: date
    state: str                    # to_request · requested · follow_up · overdue · received
    request: ReportRequest | None = None
    document: Document | None = None
    task: object = None

    @property
    def needs_action(self):
        return self.state in ("to_request", "follow_up", "overdue")

    STATE_LABELS = {"to_request": "Request to send", "requested": "Requested, waiting",
                    "follow_up": "No answer: send a reminder", "overdue": "Missing (past the deadline)",
                    "received": "Received", "not_expected": "Not expected"}

    @property
    def state_label(self):
        return self.STATE_LABELS[self.state]


def received_document(company, period_end):
    return (company.documents.filter(category__in=RECEIVED_CATEGORIES)
            .filter(Q(document_date__gte=period_end)
                    | Q(document_date__isnull=True, uploaded_at__date__gt=period_end))
            .order_by("-document_date", "-uploaded_at").first())


def first_investment(company):
    return company.investments.order_by("invest_date").values_list("invest_date", flat=True).first()


def expects_reports(company):
    return company.status == Company.Status.PORTFOLIO and company.reporting_frequency != "none"


def report_key(company, period_end):
    return f"report:{company.pk}:{period_end.isoformat()}"


def report_status(company, today, period_end=None):
    """The state of the report of ``period_end`` (by default the latest period that ended); None when no report is
    expected: the company sends none, or the period ended before our first investment."""
    if company.reporting_frequency == "none":
        return None
    period_end = period_end or last_period_end(today, company.reporting_frequency)
    first = first_investment(company)
    if first and period_end < first:
        return None
    due = period_end + timedelta(days=company.report_days or REPORT_DUE_DAYS)
    request = company.report_requests.filter(period_end=period_end).first()
    doc = received_document(company, period_end)
    sent = request.sent_on if request else None
    from core.models import Task

    task = Task.objects.filter(key=report_key(company, period_end)).first()
    if doc is not None or (request and request.received_on):
        state = "received"
    elif task is not None and task.status == Task.Status.NOT_NEEDED:
        state = "not_expected"
    elif sent and today < sent + timedelta(days=FOLLOW_UP_DAYS):
        state = "requested"                      # waiting for the answer to the request or the reminder
    elif today > due:
        state = "overdue"
    elif sent:
        state = "follow_up"
    else:
        state = "to_request"
    return ReportStatus(company, period_end, period_label(period_end, company.reporting_frequency), due, state,
                        request, doc, task)


def portfolio_report_statuses(today, company_ids=None):
    companies = Company.objects.filter(status=Company.Status.PORTFOLIO)
    if company_ids is not None:
        companies = companies.filter(pk__in=company_ids)
    statuses = (report_status(c, today) for c in companies.order_by("name"))
    return [st for st in statuses if st is not None]


# --- The request --------------------------------------------------------------------------------

def recipients(company):
    """CEO and CFO when they have an email, otherwise every contact of the company with an email."""
    people = [c for c in company.contacts.exclude(email__isnull=True).exclude(email="")]
    top = [c for c in people if role_rank(c.role) <= 1]
    return sorted(top or people, key=lambda c: (role_rank(c.role), c.full_name.lower()))


def user_name(user):
    return (user.get_full_name() or user.username) if user else ""


def request_text(status, sender=None):
    company, people = status.company, recipients(status.company)
    first = people[0].full_name.split()[0] if people else ""
    subject = f"{company.name} – {status.label} report"
    reminder = status.state in ("follow_up", "overdue") and status.request and status.request.sent_on
    lines = [f"Dear {first}," if first else "Dear all,", ""]
    if reminder:
        lines += [f"A kind reminder about our request of {status.request.sent_on:%Y-%m-%d} for the {status.label} "
                  "report, which we have not received yet.", ""]
    lines += [f"As every period, could you please send us the report for {status.label} "
              f"(period ended {status.period_end:%Y-%m-%d}) by {status.due_on:%Y-%m-%d}? Ideally it covers:",
              "",
              "- cash at the end of the period, monthly burn and revenue",
              "- main progress, milestones reached and the next ones",
              "- financing: rounds in preparation and any change in the cap table",
              "- board and shareholder meetings held or planned",
              "",
              "Many thanks and kind regards,",
              user_name(sender) or ""]
    body = "\n".join(lines).rstrip() + "\n"
    to = ",".join(p.email.strip() for p in people)
    mailto = f"mailto:{quote(to, safe='@,')}?subject={quote(subject)}&body={quote(body)}"
    return {"to": people, "subject": subject, "body": body, "mailto": mailto}
