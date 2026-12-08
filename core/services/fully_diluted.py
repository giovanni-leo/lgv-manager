"""Fully diluted shares of a company followed in simple detail (no totals per class).

The total is not recorded: it is worked out from the latest valuation of a financing round.
If the company stated it, that number is used; otherwise post-money ÷ price per share, which is the
number of shares (as common) the price was set on. A later round we did not join dilutes our stake
automatically, because its valuation carries its own post-money and price.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from core.models import Valuation


@dataclass
class FullyDiluted:
    shares: Decimal
    on: date
    source: str          # "stated" (by the company) or "worked out" (post-money / price per share)
    round_label: str = ""


def estimate(company, as_of):
    """The latest fully diluted figure on or before ``as_of``, or None when no round gives one."""
    candidates = (company.valuations.filter(valuation_date__lte=as_of, method=Valuation.Method.ROUND)
                  .select_related("share_class").order_by("-valuation_date", "-id"))
    for v in candidates:
        if v.fully_diluted_shares:
            return FullyDiluted(Decimal(v.fully_diluted_shares), v.valuation_date, "stated", v.notes or "")
        if v.post_money and v.price_per_share:
            ratio = v.share_class.conversion_ratio if v.share_class_id else Decimal(1)
            return FullyDiluted((v.post_money / (v.price_per_share / ratio)).quantize(Decimal("1")),
                                v.valuation_date, "worked out", v.notes or "")
    return None
