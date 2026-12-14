"""Each fund is a closed space: every record belongs to one fund, and a request only sees its fund's records.

The fund of the request (chosen in the top bar among the funds the user may see) is kept in a context
variable by FundMiddleware. The default manager of every model filters on it, so a page that forgets to
filter still cannot show another fund's data. Outside a request (worker, management commands) no fund is
set and nothing is filtered; the worker sets the fund of each job with ``in_fund``.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from django.conf import settings
from django.db import models
from django.db.models import Q

_current = ContextVar("current_fund", default=None)


def current_fund():
    return _current.get()


def set_current_fund(fund):
    return _current.set(fund)


def reset_current_fund(token):
    _current.reset(token)


@contextmanager
def in_fund(fund):
    token = _current.set(fund)
    try:
        yield fund
    finally:
        _current.reset(token)


class FundScopedQuerySet(models.QuerySet):
    pass


class _FundScopedManager(models.Manager.from_queryset(FundScopedQuerySet)):
    """Default manager limited to the current fund. ``lookups`` (a class attribute, so that the related
    managers Django derives from this class keep it) are the paths from the model to its fund: a record is
    visible when any of them leads to the current fund."""

    lookups = ("fund",)

    def get_queryset(self):
        qs = super().get_queryset()
        fund = _current.get()
        if fund is None:
            return qs
        condition = Q()
        for path in self.lookups:
            condition |= Q(**{path: fund})
            if getattr(settings, "FUND_SCOPE_INCLUDE_UNASSIGNED", False):
                condition |= Q(**{f"{path}__isnull": True})
        return qs.filter(condition)


def FundScopedManager(*lookups):  # noqa: N802 - used like a class in the models
    cls = type("FundScopedManager", (_FundScopedManager,), {"lookups": tuple(lookups) or ("fund",),
                                                           "__module__": __name__})
    return cls()


def default_fund():
    """The fund a new record gets when none is given: the current one, or the only fund there is."""
    fund = _current.get()
    if fund is not None:
        return fund
    from core.models import InvestingEntity

    funds = list(InvestingEntity.objects.all()[:2])
    return funds[0] if len(funds) == 1 else None
