"""One table for the company page: every financing round of the company, our part in it, our stake after it.

Rounds we did not join are shown too: they explain how our stake was diluted. Investments not tied to a
round (e.g. a position imported from the fund's books) and sales get a line of their own, at their date.
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from .fx import convert
from .ownership import ownership_company
from .portfolio import _simple_ownership


@dataclass
class HistoryRow:
    when: date | None
    label: str
    funding_round: object = None
    investments: list = field(default_factory=list)
    realization: object = None
    ours: Decimal | None = None             # our money in the round, in the fund currency
    stake: Decimal | None = None            # our stake (fully diluted, %) after the round
    leads: list = field(default_factory=list)

    @property
    def joined(self):
        return bool(self.investments)

    @property
    def what_we_got(self):
        parts = []
        for inv in self.investments:
            if inv.shares:
                parts.append(f"{inv.shares:,}".replace(",", "'") + (f" {inv.share_class.name}" if inv.share_class_id
                                                                     else ""))
            else:
                parts.append(inv.get_instrument_display())
        return " + ".join(parts)


def stake_on(company, on, fund):
    """Our fully diluted stake (%) at the end of ``on``, or None when it cannot be worked out."""
    entity_id = fund.pk if fund else None
    if company.is_simple:
        own, _fd = _simple_ownership(company, on, entity_id)
    else:
        own = ownership_company(company.pk, on, entity_id)
    return own.pct_fully_diluted if own is not None and own.my_as_converted else None


def history(company, fund):
    ccy = fund.base_currency if fund else "CHF"
    rows = []
    investments = list(company.investments.filter(**({"entity": fund} if fund else {}))
                       .select_related("share_class", "funding_round").order_by("invest_date", "id"))
    by_round = {}
    for inv in investments:
        if inv.funding_round_id:
            by_round.setdefault(inv.funding_round_id, []).append(inv)
    for r in company.funding_rounds.prefetch_related("investors__co_investor").order_by("announced_on", "id"):
        mine = by_round.pop(r.pk, [])
        when = r.announced_on or (mine[0].invest_date if mine else None)
        rows.append(HistoryRow(when, r.round_name, funding_round=r, investments=mine,
                               leads=[i.co_investor.name for i in r.investors.all() if i.is_lead]))
    for inv in investments:
        if not inv.funding_round_id:
            rows.append(HistoryRow(inv.invest_date, inv.round_name or inv.get_instrument_display(), investments=[inv]))
    for real in company.realizations.filter(**({"entity": fund} if fund else {})).order_by("realized_on"):
        rows.append(HistoryRow(real.realized_on, real.get_kind_display(), realization=real))
    rows.sort(key=lambda r: (r.when or date.max, r.funding_round is None))
    held = any(inv.shares for inv in investments)
    for row in rows:
        if row.investments:
            amounts = [convert(i.amount, i.currency, ccy, i.invest_date,
                               i.fx_to_chf if i.currency != "CHF" else None) for i in row.investments]
            row.ours = sum(amounts) if None not in amounts else None
        if held and row.when and (row.funding_round is not None or row.investments):
            row.stake = stake_on(company, row.when, fund)
    return rows
