"""Funds: selector, deals assigned to a fund, positions in the fund's currency, ECB exchange rates."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from core.models import (Company, Deal, Document, FxRate, InvestingEntity, Investment, Realization, ShareClass, ShareEvent,
                         Valuation)
from core.services import ecb
from core.services.fx import convert
from core.services.portfolio import company_summary

from .test_auth import verified_client

D = Decimal

ECB_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<gesmes:Envelope xmlns:gesmes="http://www.gesmes.org/xml/2002-08-01" xmlns="http://www.ecb.int/vocabulary/2002-08-01/eurofxref">
<gesmes:subject>Reference rates</gesmes:subject><Cube>
<Cube time="2026-11-20"><Cube currency="USD" rate="1.0600"/><Cube currency="CHF" rate="0.9300"/><Cube currency="JPY" rate="160.1"/></Cube>
<Cube time="2026-11-19"><Cube currency="USD" rate="1.0500"/><Cube currency="CHF" rate="0.9400"/></Cube>
</Cube></gesmes:Envelope>"""


def fund(name, code, currency, kind="fund"):
    return InvestingEntity.objects.create(name=name, code=code, kind=kind, base_currency=currency)


class EcbRatesTests(TestCase):
    def test_rates_are_stored_as_chf_per_unit(self):
        added = ecb.update(fetch=lambda url: ECB_XML)
        self.assertEqual(added, 4)                                          # EUR and USD, two days
        eur = FxRate.objects.get(currency="EUR", rate_date=date(2026, 11, 20)).chf_per_unit
        usd = FxRate.objects.get(currency="USD", rate_date=date(2026, 11, 20)).chf_per_unit
        self.assertEqual(eur, D("0.93000000"))
        self.assertEqual(usd, D("0.87735849"))                              # 0.93 / 1.06
        self.assertFalse(FxRate.objects.filter(currency="JPY").exists())    # only the currencies in use

    def test_existing_and_manual_rates_are_kept(self):
        FxRate.objects.create(currency="USD", rate_date=date(2026, 11, 20), chf_per_unit=D("0.5"))
        self.assertEqual(ecb.update(fetch=lambda url: ECB_XML), 3)
        self.assertEqual(FxRate.objects.get(currency="USD", rate_date=date(2026, 11, 20)).chf_per_unit, D("0.5"))
        self.assertEqual(ecb.update(fetch=lambda url: ECB_XML), 0)           # running again adds nothing


class ConvertTests(TestCase):
    def setUp(self):
        ecb.update(fetch=lambda url: ECB_XML)

    def test_through_chf(self):
        self.assertEqual(convert(D(100), "USD", "USD", date(2026, 11, 20)), D(100))
        self.assertAlmostEqual(float(convert(D(106), "USD", "EUR", date(2026, 11, 20))), 100, places=4)
        self.assertAlmostEqual(float(convert(D(100), "EUR", "CHF", date(2026, 11, 20))), 93, places=4)
        self.assertAlmostEqual(float(convert(D(93), "CHF", "EUR", date(2026, 11, 20))), 100, places=4)

    def test_latest_rate_on_or_before_the_date(self):
        self.assertAlmostEqual(float(convert(D(100), "EUR", "CHF", date(2026, 11, 21))), 93, places=4)   # a Saturday
        self.assertAlmostEqual(float(convert(D(100), "EUR", "CHF", date(2026, 11, 19))), 94, places=4)
        self.assertIsNone(convert(D(100), "EUR", "CHF", date(2020, 1, 1)))                              # none yet

    def test_the_rate_of_the_transaction_wins(self):
        self.assertEqual(convert(D(100), "USD", "CHF", date(2026, 11, 20), override_chf=D("0.9")), D(90))


class FundPositionTests(TestCase):
    def setUp(self):
        ecb.update(fetch=lambda url: ECB_XML)
        self.efh = fund("Efficient Frontier Holding SA", "EFH", "USD")
        self.lgv1 = fund("Lake Geneva Ventures 1", "LGV1", "CHF")
        self.co = Company.objects.create(name="Field Medical", status="portfolio")
        cls = ShareClass.objects.create(company=self.co, name="Series B", original_issue_price=D("1.5"),
                                        currency="USD")
        ShareEvent.objects.create(company=self.co, share_class=cls, event_type="issuance",
                                  event_date=date(2026, 6, 1), shares_delta=1000)
        Investment.objects.create(company=self.co, entity=self.efh, share_class=cls, invest_date=date(2026, 6, 1),
                                  instrument="equity", shares=100, price_per_share=D("1.5"), amount=D("150"),
                                  currency="USD")
        Valuation.objects.create(company=self.co, valuation_date=date(2026, 6, 1), method="round",
                                 price_per_share=D("3"), share_class=cls, currency="USD")
        Investment.objects.create(company=self.co, entity=self.lgv1, invest_date=date(2025, 1, 1),
                                  instrument="reported", amount=D("1000"), currency="CHF", reported_value=D("1500"),
                                  reported_value_date=date(2026, 9, 30))

    def test_each_fund_is_shown_in_its_own_currency(self):
        e = company_summary(self.co, date(2026, 11, 20), fund=self.efh)
        self.assertEqual((e.ccy, e.invested_chf, e.stake_value_chf), ("USD", D("150.00"), D("300.0")))   # 100 x 3 USD
        self.assertEqual(e.moic, D("2.00"))
        c = company_summary(self.co, date(2026, 11, 20), fund=self.lgv1)
        self.assertEqual((c.ccy, c.invested_chf, c.stake_value_chf), ("CHF", D("1000.00"), D("1500.00")))
        self.assertEqual(c.moic, D("1.50"))

    def test_a_reported_value_after_the_date_is_not_used(self):
        c = company_summary(self.co, date(2026, 6, 30), fund=self.lgv1)
        self.assertIsNone(c.stake_value_chf)

    def test_money_in_another_currency_is_converted(self):
        Realization.objects.create(company=self.co, entity=self.efh, realized_on=date(2026, 11, 20),
                                   kind=Realization.Kind.values[0], proceeds=D("93"),
                                   currency="CHF")
        e = company_summary(self.co, date(2026, 11, 20), fund=self.efh)
        self.assertAlmostEqual(float(e.realized_chf), 93 / 0.87735849, places=2)                          # CHF -> USD


@override_settings(FUND_SCOPE_INCLUDE_UNASSIGNED=False)
class FundSpaceTests(TestCase):
    """Each fund is a closed space: its own pipeline, companies, documents; nothing in common."""

    def setUp(self):
        from core.scoping import in_fund

        ecb.update(fetch=lambda url: ECB_XML)
        self.efh = fund("Efficient Frontier Holding SA", "EFH", "USD")
        self.lgv2 = fund("Lake Growth Ventures 2", "LGV2", "EUR")
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        with in_fund(self.efh):
            self.co = Company.objects.create(name="Field Medical", status="portfolio")
            Investment.objects.create(company=self.co, invest_date=date(2026, 6, 1), instrument="reported",
                                      amount=D("1000"), currency="USD", reported_value=D("1200"))
            Deal.objects.create(company=Company.objects.create(name="AlphaDeal"), stage="due_diligence",
                                round_name="A")
        with in_fund(self.lgv2):
            # The same company in the other fund is a separate record.
            self.co2 = Company.objects.create(name="Field Medical", status="portfolio")
            Investment.objects.create(company=self.co2, invest_date=date(2026, 7, 1), instrument="reported",
                                      amount=D("500"), currency="EUR", reported_value=D("500"))
            Deal.objects.create(company=Company.objects.create(name="BetaDeal"), stage="due_diligence",
                                round_name="B")

    def test_records_get_the_fund_they_are_created_in(self):
        self.assertEqual((self.co.fund, self.co2.fund), (self.efh, self.lgv2))
        self.assertEqual(Investment.objects.get(company=self.co).entity, self.efh)
        self.assertEqual(Deal.objects.get(company__name="BetaDeal").fund, self.lgv2)

    def test_pages_show_only_the_fund_in_use(self):
        page = self.client.get("/pipeline/")                                    # EFH first
        self.assertContains(page, "AlphaDeal")
        self.assertNotContains(page, "BetaDeal")
        self.assertContains(self.client.get("/portfolio/"), "USD 1&#x27;200")
        self.assertEqual(self.client.get(f"/companies/{self.co2.pk}/").status_code, 404)   # LGV2's record
        self.assertEqual(self.client.post("/fund/select/", {"fund": self.lgv2.pk, "next": "/pipeline/"})["Location"],
                         "/pipeline/")
        page = self.client.get("/pipeline/")
        self.assertContains(page, "BetaDeal")
        self.assertNotContains(page, "AlphaDeal")
        self.assertContains(self.client.get("/portfolio/"), "EUR 500")
        self.assertEqual(self.client.get(f"/companies/{self.co.pk}/").status_code, 404)
        self.assertNotContains(self.client.get("/portfolio/"), "All funds")

    def test_people_see_only_the_funds_given_to_them(self):
        from core.roles import assign_role

        toby = User.objects.create_user("toby", "t@example.com", "a-long-test-password")
        assign_role(toby, "editor")
        verified_client(self.client, toby)
        self.assertEqual(self.client.get("/pipeline/").status_code, 403)       # no fund yet
        self.lgv2.members.add(toby)
        page = self.client.get("/pipeline/")
        self.assertContains(page, "BetaDeal")
        self.assertNotContains(page, "AlphaDeal")
        self.client.post("/fund/select/", {"fund": self.efh.pk})                  # not his: ignored
        self.assertNotContains(self.client.get("/pipeline/"), "AlphaDeal")
        self.assertEqual(self.client.get("/funds/").status_code, 403)              # only administrators

    def test_new_deal_and_new_fund(self):
        self.client.post("/deals/new/", {"new_company": "OrthoFlex SA", "currency": "EUR"})
        deal = Deal.objects.get(company__name="OrthoFlex SA")
        self.assertEqual((deal.fund, deal.company.fund), (self.efh, self.efh))
        response = self.client.post("/funds/new/", {"name": "Lake Growth Ventures 3", "code": "LGV3",
                                                    "base_currency": "CHF", "notes": ""})
        self.assertRedirects(response, "/")
        lgv3 = InvestingEntity.objects.get(code="LGV3")
        self.assertEqual(lgv3.kind, "fund")
        page = self.client.get("/pipeline/")                                       # the new fund is open, empty
        self.assertNotContains(page, "AlphaDeal")
        self.assertNotContains(page, "OrthoFlex")

    def test_selector_ignores_unsafe_redirects_and_unknown_funds(self):
        response = self.client.post("/fund/select/", {"fund": "9999", "next": "https://evil.example/"})
        self.assertEqual(response["Location"], "/")

    def test_documents_belong_to_their_fund(self):
        from core.scoping import in_fund

        from .test_documents import make_document, tiny_pdf

        with in_fund(self.efh):
            make_document(self.co, "a.pdf", tiny_pdf("a"), title="Field SPA EFH")
        with in_fund(self.lgv2):
            doc = make_document(self.co2, "b.pdf", tiny_pdf("b"), title="Field SPA LGV2")
        titles = sorted(d.title for d in self.client.get("/documents/").context["page"])
        self.assertEqual(titles, ["Field SPA EFH"])
        self.assertEqual(self.client.get(doc.file.url).status_code, 404)          # the other fund's file

    def test_email_goes_to_the_fund_in_its_address(self):
        from email.message import EmailMessage

        from core.ai import mail

        msg = EmailMessage()
        msg["To"] = "intake+lgv2@gmail.com"
        self.assertEqual(mail.fund_from_message(msg), self.lgv2)
        msg.replace_header("To", "intake@gmail.com")
        self.assertIsNone(mail.fund_from_message(msg))


class SetupFundsTests(TestCase):
    def test_creates_the_three_funds_and_reuses_the_existing_entity(self):
        from django.core.management import call_command

        old = InvestingEntity.objects.create(name="Efficient Frontier Holding SA", kind="company", base_currency="CHF")
        other = InvestingEntity.objects.create(name="Old vehicle", kind="company", base_currency="CHF")
        co = Company.objects.create(name="Field Medical", status="portfolio")
        inv = Investment.objects.create(company=co, entity=other, invest_date=date(2026, 6, 1), instrument="spv",
                                        amount=D(10), currency="USD")
        deal = Deal.objects.create(company=co, stage="invested")
        sourced = Deal.objects.create(company=Company.objects.create(name="New"), stage="sourced")
        call_command("setup_funds", assign_existing="EFH", stdout=__import__("io").StringIO())
        old.refresh_from_db()
        self.assertEqual((old.code, old.kind, old.base_currency), ("EFH", "fund", "USD"))
        self.assertEqual(sorted(InvestingEntity.objects.exclude(name="Old vehicle").values_list("code", "base_currency")),
                         [("EFH", "USD"), ("LGV1", "CHF"), ("LGV2", "EUR")])
        inv.refresh_from_db()
        deal.refresh_from_db()
        sourced.refresh_from_db()
        self.assertEqual((inv.entity, deal.fund, sourced.fund), (old, old, None))
        call_command("setup_funds", stdout=__import__("io").StringIO())                      # again: nothing changes
        self.assertEqual(InvestingEntity.objects.filter(code__isnull=False).count(), 3)


class MergeFundsTests(TestCase):
    def setUp(self):
        self.efh = fund("Efficient Frontier Holding SA", "EFH", "USD")
        self.spv = fund("EFH SPV", "EFH-SPV", "USD")
        co = Company.objects.create(name="Field Medical", status="portfolio")
        self.inv = Investment.objects.create(company=co, entity=self.efh, invest_date=date(2026, 6, 1),
                                             instrument="spv", amount=D(10), currency="USD")
        self.real = Realization.objects.create(company=co, entity=self.efh, realized_on=date(2026, 7, 1),
                                               kind=Realization.Kind.values[0], proceeds=D(5), currency="USD")
        self.deal = Deal.objects.create(company=co, stage="invested", fund=self.efh)

    def run_command(self, *args):
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("merge_funds", *args, stdout=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        out = self.run_command("EFH", "EFH-SPV")
        self.assertIn("1 investment(s), 1 realization(s), 1 deal(s)", out)
        self.assertIn("Dry run", out)
        self.inv.refresh_from_db()
        self.assertEqual(self.inv.entity, self.efh)

    def test_apply_moves_everything_and_removes_the_fund(self):
        self.run_command("EFH", "EFH-SPV", "--apply")
        self.inv.refresh_from_db(), self.real.refresh_from_db(), self.deal.refresh_from_db()
        self.assertEqual((self.inv.entity, self.real.entity, self.deal.fund), (self.spv, self.spv, self.spv))
        self.assertFalse(InvestingEntity.objects.filter(code="EFH").exists())

    def test_different_currencies_are_flagged_and_unknown_or_same_funds_refused(self):
        from django.core.management import CommandError

        InvestingEntity.objects.filter(pk=self.spv.pk).update(base_currency="CHF")
        self.assertIn("The currencies differ", self.run_command("EFH", "EFH-SPV"))
        with self.assertRaises(CommandError):
            self.run_command("EFH", "NOPE")
        with self.assertRaises(CommandError):
            self.run_command("EFH", "EFH")

    def test_setup_funds_does_not_bring_efh_back_when_efh_spv_exists(self):
        from io import StringIO

        from django.core.management import call_command

        self.run_command("EFH", "EFH-SPV", "--apply")
        call_command("setup_funds", stdout=StringIO())
        self.assertEqual(sorted(InvestingEntity.objects.values_list("code", flat=True)), ["EFH-SPV", "LGV1", "LGV2"])
        self.assertEqual(InvestingEntity.objects.get(code="EFH-SPV").base_currency, "USD")


class AppNameTests(TestCase):
    def test_the_top_bar_names_the_app_not_a_fund(self):
        verified_client(self.client, User.objects.create_superuser("g", "g@example.com", "a-long-test-password"))
        page = self.client.get("/")
        self.assertContains(page, '<a class="brand" href="/">VC Manager<span class="brand-version"')
        from core.version import version_number

        self.assertContains(page, f">{version_number()}</span></a>")                 # the version, next to the name
        self.assertContains(page, "<title>VC Manager</title>")


class SplitFundsTests(TestCase):
    def test_company_in_two_funds_is_split_with_its_data(self):
        import io

        from django.core.management import call_command

        from core.models import CoInvestor, Contact, FundingRound, FundingRoundInvestor

        from .test_documents import make_document, tiny_pdf

        efh, lgv2 = fund("EFH fund", "EFH", "USD"), fund("LGV2 fund", "LGV2", "EUR")
        co = Company.objects.create(name="Field Medical", status="portfolio")
        cls = ShareClass.objects.create(company=co, name="Series B", currency="USD")
        Investment.objects.create(company=co, entity=efh, share_class=cls, invest_date=date(2026, 6, 1),
                                  instrument="equity", shares=10, amount=D(10), currency="USD")
        Investment.objects.create(company=co, entity=lgv2, share_class=cls, invest_date=date(2026, 7, 1),
                                  instrument="equity", shares=20, amount=D(20), currency="EUR")
        Contact.objects.create(full_name="Anna CEO", company=co)
        vc = CoInvestor.objects.create(name="Big VC")
        rnd = FundingRound.objects.create(company=co, round_name="Series B")
        FundingRoundInvestor.objects.create(funding_round=rnd, co_investor=vc)
        make_document(co, "spa.pdf", tiny_pdf("spa"), title="SPA")
        new = Company.objects.create(name="NewCo")
        for model in (Company, Contact, CoInvestor, Document):
            model.objects.update(fund=None)
        out = io.StringIO()
        with self.assertRaises(Exception):
            call_command("split_funds", stdout=out)                             # NewCo needs --default
        call_command("split_funds", default="LGV2", stdout=out)
        self.assertIsNone(Company.objects.get(pk=co.pk).fund)                    # dry run
        call_command("split_funds", default="LGV2", apply=True, stdout=out)
        a, b = Company.objects.filter(name="Field Medical").order_by("pk")
        self.assertEqual((a.fund, b.fund), (efh, lgv2))
        self.assertEqual(list(a.investments.values_list("entity__code", flat=True)), ["EFH"])
        self.assertEqual(list(b.investments.values_list("entity__code", flat=True)), ["LGV2"])
        self.assertEqual(b.investments.get().share_class.company, b)
        self.assertEqual([c.fund for c in Contact.objects.filter(full_name="Anna CEO").order_by("pk")], [efh, lgv2])
        docs = Document.objects.filter(title="SPA").order_by("pk")
        self.assertEqual([d.fund for d in docs], [efh, lgv2])
        self.assertNotEqual(docs[0].file.name, docs[1].file.name)
        self.assertEqual(sorted(CoInvestor.objects.filter(name="Big VC").values_list("fund__code", flat=True)),
                         ["EFH", "LGV2"])
        self.assertEqual(Company.objects.get(pk=new.pk).fund, lgv2)
        call_command("split_funds", default="LGV2", apply=True, stdout=out)     # again: nothing to do
        self.assertEqual(Company.objects.filter(name="Field Medical").count(), 2)
