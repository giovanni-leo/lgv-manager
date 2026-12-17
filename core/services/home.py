"""What the home page shows: the fund's key figures, one to-do list ordered by urgency, what is coming up."""

from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, timedelta

from django.db.models import Count
from django.urls import reverse

from core.models import FUNNEL_STAGES, Company, Deal, DealStage, InboundEmail, Interaction, Milestone, Suggestion

from .portfolio import RUNWAY_CRITICAL_MONTHS, company_summary, portfolio_totals, runway
from .reports import portfolio_report_statuses

OPEN_STAGES = [s.value for s in FUNNEL_STAGES if s != DealStage.INVESTED]
LATE_STAGES = [DealStage.DUE_DILIGENCE, DealStage.TERM_SHEET]
SOON_DAYS = 14
COMING_DAYS = 30


@dataclass
class Todo:
    kind: str            # deal · report · claude · alert · inbox
    when: date | None
    title: str
    detail: str
    url: str
    action: str

    def urgency(self, today):
        if self.kind == "alert":
            return "alert"
        if self.kind in ("claude", "inbox"):          # waiting since a date, but with no deadline
            return "soon"
        if self.when is None:
            return "later"
        if self.when < today:
            return "overdue"
        return "soon" if self.when <= today + timedelta(days=7) else "later"


def todos(user, fund, today):
    items = []
    if user.has_perm("core.view_deal"):
        for d in Deal.objects.filter(stage__in=OPEN_STAGES).select_related("company"):
            name = f"{d.company.name}" + (f" – {d.round_name}" if d.round_name else "")
            url = reverse("deal_detail", args=[d.pk])
            # One line per deal, at its earliest date: the next step and the round deadline together.
            limit = today + timedelta(days=SOON_DAYS)
            parts, dates = [], []
            if d.next_step_due and d.next_step_due <= limit:
                parts.append(f"Next step: {d.next_step or '—'} ({d.next_step_due:%m-%d})")
                dates.append(d.next_step_due)
            if d.deadline and d.deadline <= limit:
                parts.append(f"round deadline {d.deadline:%Y-%m-%d}")
                dates.append(d.deadline)
            if dates:
                items.append(Todo("deal", min(dates), name, " · ".join(parts), url, "Open deal"))
    if user.has_perm("core.view_company"):
        for st in portfolio_report_statuses(today):
            if not st.needs_action:
                continue
            detail = {"to_request": f"{st.label} report to request (due {st.due_on:%Y-%m-%d})",
                      "follow_up": f"{st.label} report: no answer to our request of {st.request.sent_on:%Y-%m-%d}"
                      if st.request and st.request.sent_on else f"{st.label} report: no answer",
                      "overdue": f"{st.label} report missing (due {st.due_on:%Y-%m-%d})"}[st.state]
            asked = bool(st.request and st.request.sent_on)
            action = "Prepare a reminder" if asked else "Prepare the request"
            items.append(Todo("report", st.due_on, st.company.name, detail,
                              reverse("report_request", args=[st.company.pk]) + "?next=/", action))
        for c in Company.objects.filter(status=Company.Status.PORTFOLIO):
            r = runway(c, today)
            if r and r.months is not None and r.months < RUNWAY_CRITICAL_MONTHS:
                items.append(Todo("alert", None, c.name, f"Runway {r.months} months (figures of {r.metric.as_of:%Y-%m})",
                                  reverse("company_detail", args=[c.pk]), "Open company"))
        from .ownership import consistency_warnings

        names = dict(Company.objects.values_list("pk", "name"))
        for w in consistency_warnings():
            if w.company_id in names:
                items.append(Todo("alert", None, names[w.company_id], f"Cap table check: {w.share_class}",
                                  reverse("company_detail", args=[w.company_id]), "Open company"))
        # Claude: pending suggestions, one line per deal or company.
        groups = OrderedDict()
        for s in (Suggestion.objects.filter(status=Suggestion.Status.PENDING).select_related("company", "deal")
                  .order_by("-created_at")):
            key = ("deal", s.deal_id) if s.deal_id else ("company", s.company_id)
            groups.setdefault(key, []).append(s)
        for (what, pk), rows in groups.items():
            first = rows[0]
            name = first.company.name + (f" – {first.deal.round_name}" if first.deal_id and first.deal.round_name else "")
            url = (reverse("deal_detail", args=[pk]) if what == "deal" else reverse("company_detail", args=[pk]))
            labels = ", ".join(sorted({r.get_target_display().lower() for r in rows}))
            items.append(Todo("claude", first.created_at.date(), name,
                              f"{len(rows)} suggestion{'s' if len(rows) != 1 else ''} to review: {labels}",
                              url + "#suggestions-card", "Review"))
    if user.has_perm("core.change_document"):
        from core.models import Document

        pending = Document.objects.filter(review_status=Document.Review.PENDING).count()
        if pending:
            items.append(Todo("inbox", None, f"{pending} document{'s' if pending != 1 else ''} to verify",
                              "New files and email attachments: confirm their company and tag",
                              reverse("documents") + "?review=1", "Verify"))
    if user.has_perm("core.view_inboundemail"):
        waiting = InboundEmail.objects.filter(status__in=["needs_company", "failed"]).count()
        if waiting:
            items.append(Todo("inbox", None, f"{waiting} email{'s' if waiting != 1 else ''}",
                              "Not understood or company not recognised: choose the company", reverse("inbox"),
                              "Open Inbox"))
        if user.is_superuser:
            from core.scoping import in_fund

            with in_fund(None):
                unrouted = InboundEmail.objects.filter(fund__isnull=True).exclude(status="rejected").count()
            if unrouted:
                items.append(Todo("inbox", None, f"{unrouted} email{'s' if unrouted != 1 else ''} without a fund",
                                  "Sent without +CODE in the address: choose the fund", reverse("inbox"), "Open Inbox"))
    rank = {"overdue": 0, "alert": 1, "soon": 2, "later": 3}
    items.sort(key=lambda t: (rank[t.urgency(today)], t.when or date.max))
    for t in items:
        t.css = t.urgency(today)
        t.days_late = (today - t.when).days if t.when and t.when < today and t.css == "overdue" else 0
    return items


def key_figures(fund, today):
    if fund is None:
        return None
    companies = (Company.objects.filter(status__in=["portfolio", "exited", "written_off"])
                 .filter(investments__isnull=False).distinct())
    summaries = [company_summary(c, today, fund) for c in companies]
    totals = portfolio_totals(summaries)
    open_deals = Deal.objects.filter(stage__in=OPEN_STAGES)
    statuses = portfolio_report_statuses(today)
    low = 0
    for c in Company.objects.filter(status=Company.Status.PORTFOLIO):
        r = runway(c, today)
        if r and r.level in ("warning", "critical"):
            low += 1
    return {"totals": totals, "ccy": fund.base_currency,
            "companies": sum(1 for s in summaries if s.company.status == "portfolio"),
            "deals": open_deals.count(), "late_deals": open_deals.filter(stage__in=LATE_STAGES).count(),
            "reports_label": statuses[0].label if statuses else "",
            "reports_received": sum(1 for s in statuses if s.state == "received"), "reports_total": len(statuses),
            "reports_missing": sum(1 for s in statuses if s.state == "overdue"), "low_runway": low}


def coming_up(today):
    end = today + timedelta(days=COMING_DAYS)
    items = []
    for i in (Interaction.objects.filter(kind__in=["general_assembly", "board", "meeting"], occurred_on__gte=today,
                                         occurred_on__lte=end).select_related("company")):
        items.append({"date": i.occurred_on, "title": i.company.name if i.company_id else "",
                      "text": i.get_kind_display(), "note": i.summary if i.summary != i.get_kind_display() else "",
                      "url": reverse("company_detail", args=[i.company_id]) if i.company_id else ""})
    for m in Milestone.objects.filter(status="planned", target_date__gte=today, target_date__lte=end).select_related(
            "company"):
        items.append({"date": m.target_date, "title": m.company.name, "text": m.title, "note": "",
                      "url": reverse("company_detail", args=[m.company_id])})
    # Round deadlines of the next two weeks are already in To do.
    for d in Deal.objects.filter(stage__in=OPEN_STAGES, deadline__gt=today + timedelta(days=SOON_DAYS),
                                 deadline__lte=end).select_related("company"):
        items.append({"date": d.deadline, "title": d.company.name, "text": "round deadline", "note": d.round_name or "",
                      "url": reverse("deal_detail", args=[d.pk])})
    statuses = [s for s in portfolio_report_statuses(today) if s.state != "received"]
    if statuses and today <= statuses[0].due_on <= end:
        items.append({"date": statuses[0].due_on, "title": f"{statuses[0].label} reports due",
                      "text": f"{len(statuses)} compan{'ies' if len(statuses) != 1 else 'y'} still to send",
                      "note": "", "url": reverse("reports")})
    return sorted(items, key=lambda x: x["date"])


def funnel():
    counts = dict(Deal.objects.values_list("stage").annotate(n=Count("id")))
    rows = [{"stage": s, "count": counts.get(s.value, 0)} for s in FUNNEL_STAGES if s != DealStage.INVESTED]
    top = max([r["count"] for r in rows] + [1])
    for r in rows:
        r["pct"] = round(100 * r["count"] / top)
    return rows
