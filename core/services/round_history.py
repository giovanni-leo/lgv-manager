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


# --- The capital table: rounds and cap table in one ---------------------------------------------------

@dataclass
class CapitalRow:
    """One layer of the company's capital: founders' shares, a round, a convertible, the option pool."""

    kind: str                    # common · round · convertible · position · pool · sale
    label: str
    when: date | None = None
    note: str = ""               # e.g. the lead investor
    price: Decimal | None = None
    post_money: Decimal | None = None
    currency: str = ""
    shares: Decimal | None = None        # outstanding today (full detail only)
    terms: str = ""
    joined: bool = False
    ours: Decimal | None = None          # our money, fund currency
    our_shares: str = ""                 # e.g. "119'853" or "→ 21'342 Series A"
    stake: Decimal | None = None
    funding_round: object = None
    investments: list = field(default_factory=list)
    realization: object = None
    share_class: object = None


def _fmt(n):
    return f"{int(n):,}".replace(",", "'")


def _terms(cls):
    if cls is None or cls.is_common:
        return ""
    mult = f"{cls.liquidation_pref_mult.normalize():f}×" if cls.liquidation_pref_mult else "no preference"
    return f"{mult} {'participating' if cls.participating else 'non-participating'}"


def capital(company, fund):
    """Rows of the capital table, oldest first, and the totals line."""
    from core.models import ShareClass, Valuation

    from .ownership import ownership_by_class

    full = not company.is_simple
    by_class = {r.share_class_id: r for r in ownership_by_class(company.pk, None, fund.pk if fund else None)}
    classes = {c.pk: c for c in ShareClass.objects.filter(company=company)}
    valuations = list(Valuation.objects.filter(company=company).exclude(price_per_share=None))
    used = set()
    rows = []
    for h in history(company, fund):
        if h.realization is not None:
            rows.append(CapitalRow("sale", h.label, h.when, realization=h.realization, joined=True))
            continue
        r = h.funding_round
        cls = next((i.share_class for i in h.investments if i.share_class_id), None)
        val = None
        if r is not None and r.announced_on:
            val = next((v for v in valuations if v.valuation_date == r.announced_on), None)
            if cls is None and val is not None and val.share_class_id:
                cls = classes.get(val.share_class_id)
            if cls is None:
                key = r.round_name.strip().lower()
                cls = next((c for c in classes.values() if c.pk not in used and not c.is_common
                            and (c.name.lower() == key or c.name.lower().startswith(key))), None)
        if cls is not None:
            used.add(cls.pk)
        inv = h.investments
        convertible = inv and all(i.instrument in ("convertible_loan", "safe") for i in inv)
        kind = "round" if r is not None else ("convertible" if convertible else "position")
        price = (val.price_per_share if val else None) or next((i.price_per_share for i in inv if i.price_per_share),
                                                                None) or (cls.original_issue_price if cls else None)
        parts = []
        for i in inv:
            if i.shares:
                parts.append(f"{_fmt(i.shares)}" + (f" {i.share_class.name}" if i.share_class_id and
                                                    (not cls or i.share_class_id != cls.pk) else ""))
            elif i.instrument in ("convertible_loan", "safe"):
                conv = i.conversions.first() if hasattr(i, "conversions") else None
                parts.append(f"→ {_fmt(conv.shares)} {conv.share_class.name}" if conv and conv.shares else
                             i.get_instrument_display())
            else:
                parts.append(i.get_instrument_display())
        row = CapitalRow(kind, h.label, h.when, note=", ".join(f"lead {n}" for n in h.leads[:1]),
                         price=price, post_money=r.post_money if r else None,
                         currency=(r.currency if r else None) or (cls.currency if cls else "") or "",
                         shares=(by_class[cls.pk].shares_outstanding if full and cls and cls.pk in by_class else None),
                         terms=_terms(cls), joined=h.joined, ours=h.ours, our_shares=" + ".join(parts),
                         stake=h.stake, funding_round=r, investments=inv, share_class=cls)
        rows.append(row)
    if full:
        for cls in classes.values():                   # founders' shares and classes without a round
            if cls.pk in used:
                continue
            first = cls.events.order_by("event_date").first() if hasattr(cls, "events") else None
            out = by_class.get(cls.pk)
            rows.append(CapitalRow("common" if cls.is_common else "round", cls.name,
                                   first.event_date if first else None, shares=out.shares_outstanding if out else None,
                                   terms=_terms(cls), currency=cls.currency or "", share_class=cls,
                                   our_shares=_fmt(out.my_shares) if out and out.my_shares else "",
                                   joined=bool(out and out.my_shares)))
        pool = company.option_pools.order_by("-as_of").first()
        if pool and (pool.authorized or pool.warrants):
            rows.append(CapitalRow("pool", "Option pool" + (" and warrants" if pool.warrants else ""), pool.as_of,
                                   shares=Decimal(pool.authorized + pool.warrants),
                                   terms=f"{_fmt(pool.granted)} granted" if pool.granted else ""))
    order = {"common": 0, "round": 1, "convertible": 1, "position": 1, "sale": 1, "pool": 2}
    rows.sort(key=lambda x: (order[x.kind], x.when or date.max))
    return rows
