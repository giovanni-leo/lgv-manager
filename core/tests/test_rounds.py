"""Recording a financing round in one step."""

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import (CoInvestor, Company, Deal, FundingRound, Investment, OptionPool, ShareClass, ShareEvent,
                         Valuation)
from core.roles import assign_role
from core.services.ownership import ownership_by_class, ownership_company
from core.services.portfolio import company_summary

from . import factories as f
from .test_auth import verified_client

D = date


class RecordRoundPageTests(TestCase):
    def setUp(self):
        self.fund = f.entity()
        self.co = Company.objects.create(name="NeuroPath SA", cap_table_detail="full")
        self.deal = Deal.objects.create(company=self.co, round_name="Series A", stage="term_sheet",
                                        pre_money=Decimal("8800000"), proposed_ticket=Decimal("400000"))
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.url = f"/companies/{self.co.pk}/rounds/new/"

    def post(self, **fields):
        data = {"round_name": "Series A", "round_date": "2026-11-10", "share_class": "", "new_class_name": "Series A",
                "price_per_share": "8", "new_shares": "250000", "currency": "CHF", "pre_money": "",
                "our_shares": "50000", "our_amount": "", "entity": self.fund.pk, "pool_size": "100000",
                "warrants": "", "lead_investors": "Alpine Health Ventures", "other_investors": "MedCorp AG",
                "notes": "", "ex_name_1": "Common", "ex_shares_1": "1000000", "ex_common_1": "on"}
        data.update(fields)
        return self.client.post(self.url + (f"?deal={self.deal.pk}"), data)

    def test_first_round_builds_the_whole_cap_table(self):
        page = self.client.get(self.url + f"?deal={self.deal.pk}")
        self.assertContains(page, "Cap table before this round")
        self.assertContains(page, 'value="Series A"')                  # prefilled from the deal

        response = self.post()
        self.assertRedirects(response, f"/companies/{self.co.pk}/", fetch_redirect_response=False)
        classes = {c.name: c for c in ShareClass.objects.filter(company=self.co)}
        self.assertTrue(classes["Common"].is_common)
        self.assertEqual(classes["Series A"].original_issue_price, Decimal("8"))
        self.assertEqual(ShareEvent.objects.get(share_class=classes["Common"]).event_date, D(2026, 11, 9))
        inv = Investment.objects.get()
        self.assertEqual((inv.shares, inv.amount, inv.entity, inv.deal), (50000, Decimal("400000.00"),
                                                                          self.fund, self.deal))
        self.assertEqual(OptionPool.objects.get().authorized, 100000)

        own = ownership_company(self.co.pk, D(2026, 11, 10))
        self.assertEqual(own.pct_basic, Decimal("4.0000"))                # 50k / 1.25M
        self.assertEqual(own.pct_fully_diluted, Decimal("3.7037"))        # 50k / 1.35M
        v = Valuation.objects.get()
        self.assertEqual((v.price_per_share, v.post_money), (Decimal("8"), Decimal("10800000.00")))  # 8 × 1.35M

        r = FundingRound.objects.get()
        self.assertEqual((r.amount, r.pre_money, r.post_money), (Decimal("2000000.00"), Decimal("8800000.00"),
                                                                 Decimal("10800000.00")))
        self.assertEqual([i.name for i in r.leads], ["Alpine Health Ventures"])
        self.deal.refresh_from_db()
        self.co.refresh_from_db()
        self.assertEqual((self.deal.stage, self.co.status), ("invested", "portfolio"))
        summary = company_summary(self.co, D(2026, 11, 11))
        self.assertEqual((summary.invested_chf, summary.stake_value), (Decimal("400000.00"), Decimal("400000")))

        company_page = self.client.get(f"/companies/{self.co.pk}/")
        self.assertContains(company_page, "Series A recorded: 250&#x27;000 new Series A shares")
        self.assertContains(company_page, "3.70%")

    def test_amount_instead_of_shares(self):
        self.post(our_shares="", our_amount="400000")
        self.assertEqual(Investment.objects.get().shares, 50000)

    def test_next_round_uses_existing_classes_and_given_pre_money(self):
        self.post()
        self.assertNotContains(self.client.get(self.url), "Cap table before this round")
        series_a = ShareClass.objects.get(name="Series A")
        self.client.post(self.url, {
            "round_name": "Series B", "round_date": "2027-06-30", "share_class": "", "new_class_name": "Series B",
            "price_per_share": "12", "new_shares": "500000", "currency": "CHF", "pre_money": "20000000",
            "our_shares": "", "our_amount": "", "entity": "", "pool_size": "", "warrants": "",
            "lead_investors": "", "other_investors": "", "notes": ""})
        r = FundingRound.objects.get(round_name="Series B")
        self.assertEqual((r.amount, r.pre_money, r.post_money), (Decimal("6000000.00"), Decimal("20000000.00"),
                                                                 Decimal("26000000.00")))
        rows = {c.share_class: c for c in ownership_by_class(self.co.pk, D(2027, 7, 1))}
        self.assertEqual(rows["Series B"].shares_outstanding, 500000)
        self.assertEqual(rows["Series A"].my_shares, 50000)               # unchanged, now diluted
        self.assertEqual(Investment.objects.count(), 1)
        self.assertEqual(ShareClass.objects.get(name="Series B").seniority, series_a.seniority + 1)

    def test_validation(self):
        response = self.post(new_class_name="", our_shares="300000")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose the share class of the round")
        self.assertFalse(ShareEvent.objects.exists())
        self.post()
        response = self.post(new_class_name="series a")
        self.assertContains(response, "already exists")

    def test_completes_a_round_found_on_the_web(self):
        FundingRound.objects.create(company=self.co, round_name="Series A", announced_on=D(2026, 11, 1),
                                    source_url="https://news.example")
        self.post()
        r = FundingRound.objects.get()
        self.assertEqual((r.source_url, r.announced_on), ("https://news.example", D(2026, 11, 10)))
        self.assertEqual(CoInvestor.objects.get(name="MedCorp AG").kind, "vc")

    def test_viewer_cannot_record(self):
        viewer = User.objects.create_user("v", "v@example.com", "a-long-test-password")
        assign_role(viewer, "viewer")
        self.fund.members.add(viewer)
        verified_client(self.client, viewer)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertNotContains(self.client.get(f"/companies/{self.co.pk}/"), "Record a financing round")

    def test_buttons(self):
        Company.objects.filter(pk=self.co.pk).update(status="portfolio")
        page = self.client.get(f"/companies/{self.co.pk}/").content.decode()
        capital = page.split('id="capital-card"')[1].split("</header>")[0]
        self.assertIn(f"/companies/{self.co.pk}/rounds/new/", capital)         # where the rounds are, once
        self.assertEqual(page.count(f"/companies/{self.co.pk}/rounds/new/"), 1)
        self.assertNotIn('<span class="badge status-portfolio">', page)        # no "Portfolio" label on the name
        self.assertContains(self.client.get(f"/deals/{self.deal.pk}/"), f"/deals/{self.deal.pk}/to-portfolio/")

    def test_open_deal_with_the_same_round_name_is_closed(self):
        self.client.post(self.url, {
            "round_name": "series a", "round_date": "2026-11-10", "share_class": "", "new_class_name": "Series A",
            "price_per_share": "8", "new_shares": "250000", "currency": "CHF", "pre_money": "", "our_shares": "50000",
            "our_amount": "", "entity": self.fund.pk, "pool_size": "", "warrants": "", "lead_investors": "",
            "other_investors": "", "notes": "", "ex_name_1": "Common", "ex_shares_1": "1000000", "ex_common_1": "on"})
        self.deal.refresh_from_db()
        self.assertEqual(self.deal.stage, "invested")
        self.assertEqual(Investment.objects.get().deal, self.deal)


class FormatTests(TestCase):
    def test_no_negative_zero(self):
        from core.templatetags.vc import ratio_pct

        self.assertEqual(ratio_pct(Decimal("-0.0000001")), "0.0%")
        self.assertEqual(ratio_pct(Decimal("-0.05")), "-5.0%")


class SimpleDetailTests(TestCase):
    """A company followed in simple detail: our position and the rounds, fully diluted worked out."""

    def setUp(self):
        self.fund = f.entity()
        self.co = Company.objects.create(name="Small Co")
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.url = f"/companies/{self.co.pk}/rounds/new/"

    def post(self, **fields):
        data = {"round_name": "Series A", "round_date": "2025-03-01", "currency": "USD", "price_per_share": "2",
                "amount_raised": "", "pre_money": "", "post_money": "20000000", "fully_diluted": "",
                "share_class": "", "new_class_name": "Series A", "our_shares": "100000", "our_amount": "",
                "entity": self.fund.pk, "lead_investors": "", "other_investors": "", "notes": ""}
        data.update(fields)
        return self.client.post(self.url, data)

    def test_simple_form_and_stake_from_post_money_over_price(self):
        self.assertContains(self.client.get(self.url), "followed in simple detail")
        self.assertEqual(self.post().status_code, 302)
        self.assertFalse(ShareEvent.objects.filter(company=self.co).exists())
        self.assertEqual(Investment.objects.get(company=self.co).amount, Decimal("200000.00"))
        s = company_summary(self.co, D(2026, 1, 1))
        self.assertTrue(s.simple)
        self.assertEqual(s.fd.shares, Decimal(10_000_000))       # 20M post-money / 2 per share
        self.assertEqual(s.ownership.pct_fully_diluted, Decimal("1.0000"))
        self.assertEqual(s.classes, [])
        self.assertEqual(s.warnings, [])

    def test_round_we_did_not_join_dilutes_the_stake(self):
        self.post()
        self.post(round_name="Series B", round_date="2026-02-01", price_per_share="4", post_money="80000000",
                  our_shares="", new_class_name="Series B")
        self.assertEqual(self.co.funding_rounds.count(), 2)
        self.assertEqual(Investment.objects.filter(company=self.co).count(), 1)
        s = company_summary(self.co, D(2026, 6, 1))
        self.assertEqual(s.fd.shares, Decimal(20_000_000))
        self.assertEqual(s.ownership.pct_fully_diluted, Decimal("0.5000"))

    def test_stated_fully_diluted_wins_and_page_renders(self):
        self.post(fully_diluted="12500000")
        s = company_summary(self.co, D(2026, 1, 1))
        self.assertEqual((s.fd.shares, s.fd.source), (Decimal(12_500_000), "stated"))
        self.assertContains(self.client.get(f"/companies/{self.co.pk}/"), "simple detail")

    def test_validation_and_mode_switch(self):
        response = self.post(price_per_share="", post_money="", our_shares="", new_class_name="")
        self.assertEqual(response.status_code, 200)
        self.client.post(f"/companies/{self.co.pk}/cap-table-detail/", {"detail": "full"})
        self.co.refresh_from_db()
        self.assertEqual(self.co.cap_table_detail, "full")
        self.assertContains(self.client.get(self.url), "Cap table before this round")


class DealFlowAndPortfolioTests(TestCase):
    """Deals work on pipeline companies; the portfolio has its own records."""

    def setUp(self):
        self.fund = f.entity()
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.held = Company.objects.create(name="Laza Medical", status="portfolio")

    def test_follow_on_deal_uses_a_pipeline_twin_and_goes_back_to_the_held_company(self):
        self.client.post("/deals/new/", {"company": self.held.pk, "currency": "USD", "round_name": "Series B"})
        deal = Deal.objects.get()
        self.assertNotEqual(deal.company, self.held)
        self.assertEqual((deal.company.name, deal.company.status, deal.portfolio_company),
                         ("Laza Medical", "prospect", self.held))
        page = self.client.get(f"/deals/{deal.pk}/to-portfolio/")
        self.assertContains(page, "probably a follow-on")
        response = self.client.post(f"/deals/{deal.pk}/to-portfolio/", {"mode": "existing",
                                                                         "company": self.held.pk})
        self.assertRedirects(response, f"/companies/{self.held.pk}/rounds/new/?deal={deal.pk}",
                             fetch_redirect_response=False)
        deal.refresh_from_db()
        self.assertEqual((deal.stage, deal.portfolio_company), ("invested", self.held))
        self.assertEqual(deal.company.status, "archived")                       # the twin had no other deal
        self.assertEqual(self.client.get(response["Location"]).status_code, 200)

    def test_new_company_becomes_the_portfolio_company(self):
        from core.services.pipeline import bring_to_portfolio

        target = Company.objects.create(name="NewCo")
        deal = Deal.objects.create(company=target, round_name="Seed", stage="term_sheet")
        self.assertEqual(bring_to_portfolio(deal), target)
        target.refresh_from_db()
        self.assertEqual(target.status, "portfolio")
        self.assertNotContains(self.client.get("/pipeline/"), f'href="/deals/{deal.pk}/"')


class SeparateMigrationTests(TestCase):
    def test_open_deals_on_portfolio_companies_move_to_a_twin(self):
        import importlib

        from django.apps import apps

        from core.models import Document, Interaction

        separate = importlib.import_module("core.migrations.0026_separate_deal_flow").separate
        held = Company.objects.create(name="Laza Medical", status="portfolio", sector="MedTech")
        old = Deal.objects.create(company=held, stage="invested", round_name="Seed")
        follow = Deal.objects.create(company=held, stage="due_diligence", round_name="Series B")
        Interaction.objects.create(company=held, deal=follow, kind="note", occurred_on="2026-12-01", summary="DD call")
        Interaction.objects.create(company=held, kind="board", occurred_on="2026-11-01", summary="Board")
        separate(apps, None)
        old.refresh_from_db()
        follow.refresh_from_db()
        self.assertEqual((old.company, old.portfolio_company), (held, held))
        self.assertEqual((follow.company.status, follow.company.sector, follow.portfolio_company),
                         ("prospect", "MedTech", held))
        self.assertEqual(Interaction.objects.get(summary="DD call").company, follow.company)
        self.assertEqual(Interaction.objects.get(summary="Board").company, held)
        self.assertFalse(Document.objects.exists())


class RoundHistoryTests(TestCase):
    """Rounds and our position in one table."""

    def setUp(self):
        self.fund = f.entity()
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.co = Company.objects.create(name="Small Co", status="portfolio")
        self.url = f"/companies/{self.co.pk}/rounds/new/"

    def round(self, **fields):
        data = {"round_name": "Seed", "round_date": "2024-03-01", "currency": "CHF", "price_per_share": "2",
                "amount_raised": "2000000", "pre_money": "", "post_money": "10000000", "fully_diluted": "",
                "share_class": "", "new_class_name": "Seed", "our_shares": "100000", "our_amount": "",
                "entity": self.fund.pk, "lead_investors": "Alpine", "other_investors": "", "notes": ""}
        data.update(fields)
        self.assertEqual(self.client.post(self.url, data).status_code, 302)

    def test_rounds_with_and_without_us_and_the_stake_after_each(self):
        from core.services.round_history import history

        self.round()
        self.round(round_name="Series A", round_date="2025-06-01", price_per_share="5", post_money="50000000",
                   amount_raised="10000000", our_shares="", new_class_name="Series A", lead_investors="Big VC")
        Investment.objects.create(company=self.co, entity=self.fund, invest_date=D(2025, 9, 1),
                                  instrument="convertible_loan", amount=Decimal(50000), currency="CHF")
        rows = history(self.co, self.fund)
        self.assertEqual([(r.label, r.joined) for r in rows],
                         [("Seed", True), ("Series A", False), ("Convertible loan", True)])
        self.assertEqual(rows[0].ours, Decimal("200000.00"))
        self.assertEqual(rows[0].stake, Decimal("2.0000"))                 # 100k of 5M FD (10M / 2)
        self.assertEqual(rows[1].stake, Decimal("1.0000"))                 # diluted: 100k of 10M FD
        self.assertEqual(rows[0].leads, ["Alpine"])
        page = self.client.get(f"/companies/{self.co.pk}/")
        self.assertContains(page, "Capital and our position")
        self.assertContains(page, "not joined")
        self.assertContains(page, "≈ 1.00%")
        self.assertNotContains(page, "Our investments")                   # the old card is gone

    def test_existing_investments_are_linked_to_their_round(self):
        import importlib

        from django.apps import apps

        link = importlib.import_module("core.migrations.0029_link_investments_to_rounds").link
        seed = FundingRound.objects.create(company=self.co, round_name="Seed", announced_on=D(2024, 3, 1))
        a = FundingRound.objects.create(company=self.co, round_name="Series A", announced_on=D(2025, 6, 1))
        by_name = Investment.objects.create(company=self.co, entity=self.fund, invest_date=D(2024, 1, 1),
                                            instrument="convertible_loan", amount=1, round_name="seed")
        by_date = Investment.objects.create(company=self.co, entity=self.fund, invest_date=D(2025, 6, 20),
                                            instrument="convertible_loan", amount=1)
        alone = Investment.objects.create(company=self.co, entity=self.fund, invest_date=D(2020, 1, 1),
                                          instrument="convertible_loan", amount=1)
        link(apps, None)
        for inv in (by_name, by_date, alone):
            inv.refresh_from_db()
        self.assertEqual((by_name.funding_round, by_date.funding_round, alone.funding_round), (seed, a, None))
