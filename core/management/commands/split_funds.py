"""Put every record in its fund, now that each fund is a separate space.

    python manage.py split_funds --default LGV2            # dry run: shows what would happen
    python manage.py split_funds --default LGV2 --apply    # does it

A company's fund is the fund of its investments, realizations, deals and report sections. A company
linked to two funds is split: the fund that comes first (by short name) keeps the record, every other fund
gets its own copy (cap table, rounds, contacts, events, documents with a copy of each file), and that
fund's investments, deals and report sections move to its copy. Records tied to no fund at all (a new
company, a contact without company...) go to the --default fund. Running it again changes nothing.
Make a backup first (`docker compose run --rm backup run`).
"""

import copy

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.models import (CoInvestor, Company, CompanyMetric, Contact, Deal, Document, DocumentFolder, DocumentLink,
                         FundingRound, FundingRoundInvestor, FundReportCompany, InboundEmail, Interaction,
                         InvestingEntity, Investment, Milestone, OptionPool, Realization, ReportRequest,
                         RoundParticipant, ShareClass, ShareEvent, Valuation)


def clone(obj, **changes):
    new = copy.copy(obj)
    new.pk = None
    if hasattr(new, "id"):
        new.id = None
    new._state = copy.copy(obj._state)
    new._state.adding = True
    for key, value in changes.items():
        setattr(new, key, value)
    new.save()
    return new


def linked_funds(company):
    ids = set(company.investments.values_list("entity_id", flat=True))
    ids |= set(company.realizations.values_list("entity_id", flat=True))
    ids |= set(company.deals.exclude(fund=None).values_list("fund_id", flat=True))
    ids |= set(FundReportCompany.objects.filter(company=company).values_list("report__fund_id", flat=True))
    return ids


class Command(BaseCommand):
    help = "Assign every record to its fund and split companies held by two funds."

    def add_arguments(self, parser):
        parser.add_argument("--default", help="Short name of the fund for records tied to no fund.")
        parser.add_argument("--apply", action="store_true", help="Write to the database (default: dry run).")

    def handle(self, *args, default=None, apply=False, **options):
        funds = {f.pk: f for f in InvestingEntity.objects.order_by("code", "name")}
        if not funds:
            raise CommandError("There is no fund yet: create one first (Funds › New fund).")
        order = list(funds)
        fallback = None
        if default:
            fallback = next((f for f in funds.values() if (f.code or "").lower() == default.lower()), None)
            if fallback is None:
                raise CommandError(f"No fund with short name {default!r}.")
        elif len(funds) == 1:
            fallback = next(iter(funds.values()))

        plan, missing = [], []
        for company in Company.objects.filter(fund__isnull=True).order_by("name"):
            ids = sorted(linked_funds(company), key=order.index)
            if not ids:
                if fallback is None:
                    missing.append(company.name)
                    continue
                ids = [fallback.pk]
            plan.append((company, [funds[i] for i in ids]))
        for company, targets in plan:
            note = f" + copies for {', '.join(f.code for f in targets[1:])}" if len(targets) > 1 else ""
            self.stdout.write(f"{company.name:<40} → {targets[0].code}{note}")
        loose = {
            "contacts without company": Contact.objects.filter(fund__isnull=True, company__isnull=True).count(),
            "co-investors": CoInvestor.objects.filter(fund__isnull=True).count(),
        }
        for label, n in loose.items():
            if n:
                self.stdout.write(f"{n} {label}: by the funds that use them, otherwise "
                                  f"{fallback.code if fallback else '(needs --default)'}")
        if missing:
            raise CommandError(f"{len(missing)} compan(ies) belong to no fund ({', '.join(missing[:8])}…): "
                               "give --default CODE.")
        if not apply:
            self.stdout.write(self.style.NOTICE(f"Dry run: {len(plan)} compan(ies), "
                                                f"{sum(len(t) > 1 for _, t in plan)} to split. Add --apply."))
            return
        with transaction.atomic():
            for company, targets in plan:
                self._assign(company, targets[0])
                for fund in targets[1:]:
                    self._split(company, fund)
            self._loose(fallback)
        self.stdout.write(self.style.SUCCESS(f"Done: {len(plan)} compan(ies) assigned, "
                                             f"{sum(len(t) - 1 for _, t in plan)} cop(ies) made."))

    # --- one company ---------------------------------------------------------------------------------

    def _assign(self, company, fund):
        Company.objects.filter(pk=company.pk).update(fund=fund)
        company.fund = fund
        company.contacts.filter(fund__isnull=True).update(fund=fund)
        Document.objects.filter(company=company, fund__isnull=True).update(fund=fund)
        Document.objects.filter(company__isnull=True, deal__company=company, fund__isnull=True).update(fund=fund)
        InboundEmail.objects.filter(company=company, fund__isnull=True).update(fund=fund)
        company.deals.filter(fund__isnull=True).update(fund=fund)

    def _split(self, company, fund):
        """A copy of the company for ``fund``, which takes that fund's money, deals and report sections."""
        twin = clone(company, fund=fund)
        classes = {c.pk: clone(c, company=twin) for c in company.share_classes.all()}
        folders = {f.pk: clone(f, company=twin) for f in company.document_folders.all()}
        docs = {}
        for doc in Document.objects.filter(company=company, deal__isnull=True):
            docs[doc.pk] = self._copy_document(doc, company=twin, fund=fund, folder_id=folders.get(doc.folder_id).pk
                                               if doc.folder_id in folders else None)
        for e in company.share_events.all():
            clone(e, company=twin, share_class=classes[e.share_class_id],
                  source_document=docs.get(e.source_document_id))
        for v in company.valuations.all():
            clone(v, company=twin, share_class=classes.get(v.share_class_id))
        for model in (OptionPool, CompanyMetric, Milestone, ReportRequest):
            for row in model.objects.filter(company=company):
                clone(row, company=twin)
        for r in company.funding_rounds.all():
            new = clone(r, company=twin)
            for inv in FundingRoundInvestor.objects.filter(funding_round=r):
                clone(inv, funding_round=new)
        people = {c.pk: clone(c, company=twin, fund=fund) for c in company.contacts.all()}
        moved_deals = list(company.deals.filter(fund=fund))
        for i in company.interactions.filter(deal__isnull=True):
            clone(i, company=twin, contact=people.get(i.contact_id) or i.contact)
        # The fund's own records move to the copy.
        for inv in company.investments.filter(entity=fund):
            inv.company, inv.share_class = twin, classes.get(inv.share_class_id)
            inv.source_document = docs.get(inv.source_document_id)
            inv.save()
        for real in company.realizations.filter(entity=fund):
            real.company, real.share_class = twin, classes.get(real.share_class_id)
            real.save()
        for deal in moved_deals:
            Deal.objects.filter(pk=deal.pk).update(company=twin)
            Document.objects.filter(deal=deal).update(company=twin, fund=fund, folder=None)
            Interaction.objects.filter(deal=deal).update(company=twin)
            InboundEmail.objects.filter(deal=deal).update(company=twin, fund=fund)
            for p in RoundParticipant.objects.filter(deal=deal, contact_id__in=people):
                p.contact = people[p.contact_id]
                p.save(update_fields=["contact"])
        FundReportCompany.objects.filter(company=company, report__fund=fund).update(company=twin)
        DocumentLink.objects.filter(investment__company=twin).exclude(document__fund=fund).delete()

    def _copy_document(self, doc, **changes):
        with doc.file.open("rb") as fh:
            data = fh.read()
        new = copy.copy(doc)
        new.pk = None
        new._state = copy.copy(doc._state)
        new._state.adding = True
        for key, value in changes.items():
            setattr(new, key, value)
        new.file.save(doc.original_filename, ContentFile(data), save=False)
        new.save()
        return new

    # --- what has no company ---------------------------------------------------------------------------

    def _loose(self, fallback):
        for contact in Contact.objects.filter(fund__isnull=True):
            contact.fund = contact.company.fund if contact.company_id else fallback
            contact.save(update_fields=["fund"])
        for doc in Document.objects.filter(fund__isnull=True):
            doc.fund = (doc.company.fund if doc.company_id else None) or (doc.deal.fund if doc.deal_id else None) \
                or fallback
            Document.objects.filter(pk=doc.pk).update(fund=doc.fund)
        for deal in Deal.objects.filter(fund__isnull=True):
            Deal.objects.filter(pk=deal.pk).update(fund=deal.company.fund or fallback)
        for email in InboundEmail.objects.filter(fund__isnull=True).exclude(company__isnull=True):
            InboundEmail.objects.filter(pk=email.pk).update(fund=email.company.fund)
        # Co-investors: one per fund that uses them.
        for inv in CoInvestor.objects.filter(fund__isnull=True):
            users = {}
            for fri in FundingRoundInvestor.objects.filter(co_investor=inv).select_related("funding_round__company"):
                users.setdefault(fri.funding_round.company.fund_id, []).append(fri)
            for rp in RoundParticipant.objects.filter(co_investor=inv).select_related("deal"):
                users.setdefault(rp.deal.fund_id, []).append(rp)
            for c in Contact.objects.filter(co_investor=inv):
                users.setdefault(c.fund_id, []).append(c)
            users.pop(None, None)
            fund_ids = sorted(users) or ([fallback.pk] if fallback else [])
            if not fund_ids:
                continue
            CoInvestor.objects.filter(pk=inv.pk).update(fund_id=fund_ids[0])
            for fund_id in fund_ids[1:]:
                twin = CoInvestor.objects.filter(fund_id=fund_id, name=inv.name).first() or clone(
                    inv, fund_id=fund_id)
                for row in users[fund_id]:
                    row.co_investor = twin
                    row.save(update_fields=["co_investor"])
