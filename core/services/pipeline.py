"""Deal flow and portfolio are kept apart.

A deal works on a pipeline company (status "prospect"): its documents, contacts and notes stay there. The
portfolio has its own company records, which only change when a round is recorded. A deal about a company
already in the portfolio (a follow-on) works on a pipeline "twin" of it. When the deal is invested, "bring
to portfolio" either turns its pipeline company into a portfolio company, or adds the round to an existing
portfolio company.
"""

import re

from django.db import transaction

from core.models import Company, Contact, Deal, DealStage

TWIN_FIELDS = ["name", "legal_name", "country", "city", "website", "sector", "description", "aliases", "fund"]


def _key(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def pipeline_twin(company):
    """The pipeline record of a portfolio company (created if needed), for a new deal about it."""
    if company.status == Company.Status.PROSPECT:
        return company
    twin = (Company.objects.filter(status=Company.Status.PROSPECT, name__iexact=company.name).first()
            or Company.objects.create(status=Company.Status.PROSPECT,
                                      **{f: getattr(company, f) for f in TWIN_FIELDS}))
    return twin


def matching_portfolio_company(deal):
    """The portfolio company a deal's round most likely belongs to."""
    if deal.portfolio_company_id:
        return deal.portfolio_company
    key = _key(deal.company.name)
    for company in Company.objects.exclude(status__in=[Company.Status.PROSPECT, Company.Status.ARCHIVED]):
        if _key(company.name) == key:
            return company
    return None


@transaction.atomic
def bring_to_portfolio(deal, existing=None):
    """Link the invested deal to its portfolio company. Returns that company.

    Without ``existing`` the deal's pipeline company becomes the portfolio company (its documents,
    contacts and notes go with it). With ``existing`` the round is added to that portfolio company: the
    deal's documents move there, and its contacts are copied unless already known."""
    target = deal.company
    if existing is None:
        if target.status == Company.Status.PROSPECT:
            target.status = Company.Status.PORTFOLIO
            target.save(update_fields=["status", "updated_at"])
        portfolio = target
    else:
        portfolio = existing
        deal.documents.update(company=portfolio, folder=None)
        known = {(c.email or "").lower() for c in portfolio.contacts.all() if c.email} | {
            c.full_name.lower() for c in portfolio.contacts.all()}
        for c in target.contacts.all():
            if (c.email or "").lower() in known or c.full_name.lower() in known:
                continue
            Contact.objects.create(company=portfolio, fund=portfolio.fund, full_name=c.full_name, email=c.email,
                                   phone=c.phone, role=c.role, notes=c.notes)
        if portfolio.status == Company.Status.PROSPECT:
            portfolio.status = Company.Status.PORTFOLIO
            portfolio.save(update_fields=["status", "updated_at"])
        if target != portfolio and not target.deals.exclude(pk=deal.pk).filter(
                stage__in=[s for s in DealStage.values if s not in ("invested", "passed")]).exists():
            target.status = Company.Status.ARCHIVED          # its history stays reachable from the deal
            target.save(update_fields=["status", "updated_at"])
    deal.portfolio_company = portfolio
    if deal.stage != DealStage.INVESTED:
        from django.utils import timezone

        deal.stage = DealStage.INVESTED
        deal.closed_on = deal.closed_on or timezone.localdate()
    deal.save()
    return portfolio


def deal_for_round(company, deal_id):
    """A deal that may record a round on ``company``: its own deal, or a deal brought to it."""
    from django.db.models import Q

    return Deal.objects.filter(Q(company=company) | Q(portfolio_company=company), pk=deal_id).first()
