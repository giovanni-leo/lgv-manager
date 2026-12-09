"""Figures of the quarterly investor report of a fund, from the portfolio."""

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Q

from core.models import Company, FundReport, FundReportCompany, Investment, Realization, Valuation

from .fx import convert
from .reports import last_period_end, period_label

ZERO = Decimal(0)
UPDATE_CATEGORIES = ["investor_report", "financials", "board_material", "board_minutes", "general_assembly"]


def quarter_start(period_end):
    """First day of the quarter that ends on ``period_end``."""
    month = period_end.month - 2
    return date(period_end.year, month, 1)


def round_label(inv):
    if inv.round_name:
        return inv.round_name
    if inv.deal_id and inv.deal.round_name:
        return inv.deal.round_name
    if inv.instrument == Investment.Instrument.REPORTED:
        return ""
    return inv.get_instrument_display()


@dataclass
class ValuationRow:
    company: Company
    invested_on: date
    round: str
    cost: Decimal
    fair_value: Decimal | None
    realized: Decimal = ZERO
    is_new: bool = False

    @property
    def total(self):
        return None if self.fair_value is None else self.fair_value + self.realized

    @property
    def multiple(self):
        return (self.total / self.cost) if self.total is not None and self.cost else None


@dataclass
class Valuation_:
    rows: list = field(default_factory=list)
    valued_on: date | None = None          # latest revaluation used
    missing: list = field(default_factory=list)

    def total(self, attr):
        values = [getattr(r, attr) for r in self.rows]
        return sum((v for v in values if v is not None), ZERO)

    @property
    def multiple(self):
        cost = self.total("cost")
        return self.total("total") / cost if cost else None


def _fair_value(inv, period_end, ccy, out):
    """Value of one investment at the quarter end, in the fund currency."""
    if inv.instrument == Investment.Instrument.REPORTED:
        if inv.reported_value is not None and (inv.reported_value_date is None or inv.reported_value_date <= period_end):
            out.valued_on = max(filter(None, [out.valued_on, inv.reported_value_date])) if inv.reported_value_date \
                else out.valued_on
            return convert(inv.reported_value, inv.currency, ccy, period_end)
        return convert(inv.amount, inv.currency, ccy, period_end)
    v = (inv.company.valuations.filter(valuation_date__lte=period_end).select_related("share_class")
         .order_by("-valuation_date", "-id").first())
    if v is not None and v.method == Valuation.Method.WRITE_OFF:
        return ZERO
    if inv.shares and v is not None and v.price_per_share and v.valuation_date >= inv.invest_date:
        ratio_class = inv.share_class.conversion_ratio if inv.share_class_id else Decimal(1)
        ratio_val = v.share_class.conversion_ratio if v.share_class_id else Decimal(1)
        value = Decimal(inv.shares) * ratio_class * v.price_per_share / ratio_val
        out.valued_on = max(filter(None, [out.valued_on, v.valuation_date]))
        return convert(value, v.currency, ccy, period_end)
    return convert(inv.amount, inv.currency, ccy, period_end)      # held at cost


def valuation(fund, period_end):
    """One row per investment of the fund, grouped by company, with realised proceeds on the company's last row."""
    ccy = fund.base_currency
    start = quarter_start(period_end)
    out = Valuation_()
    investments = (Investment.objects.filter(entity=fund, invest_date__lte=period_end)
                   .select_related("company", "deal", "share_class").order_by("company__name", "invest_date", "id"))
    by_company = {}
    for inv in investments:
        cost = convert(inv.amount, inv.currency, ccy, inv.invest_date, inv.fx_to_chf if inv.currency != "CHF" else None)
        fv = _fair_value(inv, period_end, ccy, out)
        if cost is None or fv is None:
            out.missing.append(f"{inv.company.name} {inv.invest_date}: exchange rate {inv.currency}/{ccy} missing")
        row = ValuationRow(inv.company, inv.invest_date, round_label(inv), cost or ZERO, fv,
                           is_new=inv.invest_date >= start)
        by_company.setdefault(inv.company_id, []).append(row)
    for real in Realization.objects.filter(entity=fund, realized_on__lte=period_end):
        rows = by_company.get(real.company_id)
        amount = convert(real.proceeds, real.currency, ccy, real.realized_on)
        if rows and amount is not None:
            rows[0].realized += amount
    for rows in sorted(by_company.values(), key=lambda rs: rs[0].company.name.lower()):
        out.rows.extend(rows)
    return out


def quarter_investments(fund, period_end):
    return list(Investment.objects.filter(entity=fund, invest_date__gte=quarter_start(period_end),
                                          invest_date__lte=period_end)
                .select_related("company", "deal").order_by("invest_date", "id"))


def fund_companies(fund, period_end):
    """Portfolio companies the fund holds at the quarter end."""
    return (Company.objects.filter(investments__entity=fund, investments__invest_date__lte=period_end)
            .exclude(status__in=["exited", "written_off", "archived"]).distinct().order_by("name"))


def start_report(fund, period_end=None, user=None):
    """Create the report of a quarter, carrying over taglines, order and fund figures from the previous one."""
    from django.utils import timezone

    period_end = period_end or last_period_end(timezone.localdate())
    report, created = FundReport.objects.get_or_create(fund=fund, period_end=period_end,
                                                       defaults={"created_by": user})
    previous = FundReport.objects.filter(fund=fund, period_end__lt=period_end).order_by("-period_end").first()
    if created and previous:
        report.committed_capital = previous.committed_capital
        report.drawdowns = previous.drawdowns
        report.distributions = previous.distributions
        report.save()
    sync_sections(report, previous)
    return report


def sync_sections(report, previous=None):
    """One section per company of the fund (new companies are added; nothing is deleted)."""
    if previous is None:
        previous = (FundReport.objects.filter(fund=report.fund, period_end__lt=report.period_end)
                    .order_by("-period_end").first())
    old = {s.company_id: s for s in previous.sections.all()} if previous else {}
    have = set(report.sections.values_list("company_id", flat=True))
    for company in fund_companies(report.fund, report.period_end):
        if company.pk in have:
            continue
        prev = old.get(company.pk)
        tagline = prev.tagline if prev else _first_sentence(company.description)
        FundReportCompany.objects.create(report=report, company=company, tagline=tagline,
                                         position=prev.position if prev else 100)


def _first_sentence(text):
    text = (text or "").strip()
    return text.split(". ")[0].rstrip(".") if text else ""


def update_documents(company, period_end):
    """Documents that tell what happened in the quarter: reports and board papers of the quarter or just after."""
    start = quarter_start(period_end)
    return (company.documents.filter(category__in=UPDATE_CATEGORIES)
            .filter(Q(document_date__gte=start, document_date__lte=period_end + timedelta(days=75))
                    | Q(document_date__isnull=True, uploaded_at__date__gte=start))
            .order_by("-document_date", "-uploaded_at"))


def label(report):
    return period_label(report.period_end)
