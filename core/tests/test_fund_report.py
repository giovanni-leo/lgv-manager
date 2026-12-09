"""The quarterly investor report of a fund."""

from datetime import date
from decimal import Decimal
from io import BytesIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import TestCase
from docx import Document as WordDocument

from core.ai import claude, jobs
from core.ai.schemas import CompanyUpdateDraft
from core.models import AiJob, Company, FundReport, InvestingEntity, Investment, Realization
from core.services import report_docx
from core.services.fund_report import quarter_start, start_report, valuation

from .test_auth import verified_client
from .test_documents import make_document, tiny_pdf

D = date


def template_docx():
    """A small report with the structure of the real one (Q3 2026, valued as of 30th June 2026)."""
    doc = WordDocument()
    doc.add_paragraph("Investor Report | Q3 2026")
    doc.add_paragraph("All data in this report is as of 30.09.2026 unless otherwise stated.")
    doc.add_paragraph("Companies Update\t8")                       # table of contents line
    doc.add_paragraph("Dear Investor,")
    doc.add_paragraph("Old letter paragraph.")
    doc.add_paragraph("")
    doc.add_paragraph("Kind regards,")
    doc.add_paragraph("Investments in the Quarter")
    doc.add_paragraph("One follow-on investment was made during Q3 2026:")
    doc.add_paragraph("Old Co (CHF 1 in July).", style="List Bullet")
    doc.add_paragraph("We keep supporting the portfolio.")
    doc.add_paragraph("Key highlights this quarter include:")
    doc.add_paragraph("Old highlight.", style="List Bullet")
    doc.add_paragraph("Fund Information")
    t = doc.add_table(rows=3, cols=3)
    for r, cells in enumerate([["", "30 Sep 2026 (CHF)", "% Committed Capital"],
                               ["Signed Committed Capital", "100", "100%"], ["Total Drawdowns1", "50", "50%"]]):
        for c, text in enumerate(cells):
            t.cell(r, c).text = text
    doc.add_paragraph("Portfolio Valuation (as of 30th June 2026)")
    header = ["Company Name", "Location", "Industry", "Date of investment", "Round", "Invested/Cost*",
              "Unrealised Fair Value2", "Realised Value", "Total Value4", "Cost Multiple", "Gross IRR"]
    v = doc.add_table(rows=4, cols=11)
    for c, text in enumerate(header):
        v.cell(0, c).text = text
    for r in (1, 2):
        for c in range(11):
            v.cell(r, c).text = f"old {r}.{c}"
    v.cell(3, 0).text = "Total1 (CHF) excl. cash"
    doc.add_paragraph("Revaluations of the portfolio are as at 30 June 2026.")
    doc.add_paragraph("Companies Updates")
    doc.add_paragraph("Please see below the highlights of some of our portfolio companies.")
    doc.add_paragraph("▪  Old Co")
    doc.add_paragraph("What Old Co does")
    doc.add_paragraph("Old Co text.")
    doc.add_paragraph("Q3 2026")
    doc.add_paragraph("Disclaimer")
    doc.add_paragraph("Legal text.")
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def texts(data):
    doc = WordDocument(BytesIO(data))
    paras = [p.text for p in doc.paragraphs]
    tables = [[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]
    return paras, tables, doc


class FundReportMixin:
    def make_fund(self):
        self.fund = InvestingEntity.objects.create(name="Lake Geneva Ventures 1", code="LGV1", kind="fund",
                                                   base_currency="CHF")
        self.alpha = Company.objects.create(name="Alpha Medical SA", country="CH", sector="MedTech",
                                            status="portfolio", description="Catheters for kids. Founded 2019.")
        self.beta = Company.objects.create(name="Beta AG", country="CH", sector="BioTech", status="portfolio")
        for company, when, rnd, cost, value in [(self.alpha, D(2021, 12, 1), "Seed", 100000, 250000),
                                                (self.alpha, D(2026, 11, 5), "Series A", 50000, 50000),
                                                (self.beta, D(2022, 3, 1), "CLA", 80000, 40000)]:
            Investment.objects.create(company=company, entity=self.fund, invest_date=when, instrument="reported",
                                      round_name=rnd, amount=Decimal(cost), currency="CHF",
                                      reported_value=Decimal(value), reported_value_date=D(2026, 6, 30))
        Realization.objects.create(company=self.beta, entity=self.fund, realized_on=D(2025, 1, 1), kind="sale",
                                   proceeds=Decimal(10000), currency="CHF")


class ValuationTests(FundReportMixin, TestCase):
    def test_rows_totals_and_new_investments(self):
        self.make_fund()
        self.assertEqual(quarter_start(D(2026, 12, 31)), D(2026, 10, 1))
        val = valuation(self.fund, D(2026, 12, 31))
        self.assertEqual([(r.company.name, r.round, r.is_new) for r in val.rows],
                         [("Alpha Medical SA", "Seed", False), ("Alpha Medical SA", "Series A", True),
                          ("Beta AG", "CLA", False)])
        self.assertEqual(val.total("cost"), Decimal(230000))
        self.assertEqual(val.total("total"), Decimal(350000))       # 250k + 50k + 40k + 10k realised
        self.assertEqual(val.valued_on, D(2026, 6, 30))
        self.assertEqual(len(valuation(self.fund, D(2026, 9, 30)).rows), 2)


class WordTests(FundReportMixin, TestCase):
    def test_built_on_the_previous_report(self):
        self.make_fund()
        report = start_report(self.fund, D(2026, 12, 31))
        report.executive_summary = "We are pleased to present Q4.\n\nSecond paragraph."
        report.committed_capital, report.drawdowns = Decimal(1000), Decimal(800)
        report.save()
        alpha = report.sections.get(company=self.alpha)
        self.assertEqual(alpha.tagline, "Catheters for kids")
        alpha.include, alpha.body, alpha.highlight = True, "Alpha did well.\n\nMore news.", "Alpha Medical grew."
        alpha.save()
        paras, tables, doc = texts(report_docx.build(report, BytesIO(template_docx())))
        joined = "\n".join(paras)
        self.assertIn("Investor Report | Q4 2026", paras)
        self.assertIn("as of 31.12.2026", joined)
        self.assertNotIn("Q3 2026", joined)
        start = paras.index("Dear Investor,")
        self.assertEqual(paras[start + 1:start + 3], ["We are pleased to present Q4.", "Second paragraph."])
        self.assertNotIn("Old letter paragraph.", joined)
        self.assertIn("One investment was made during Q4 2026:", paras)
        self.assertIn("Alpha Medical SA (CHF 50,000 Series A in November).", paras)
        self.assertIn("We keep supporting the portfolio.", paras)
        self.assertIn("Alpha Medical grew.", paras)                  # highlight of the company
        self.assertNotIn("Old highlight.", joined)
        self.assertEqual(tables[0][0][1], "31 Dec 2026 (CHF)")
        self.assertEqual(tables[0][1][1:], ["1,000", "100%"])
        self.assertEqual(tables[0][2][1:], ["800", "80%"])
        val = tables[1]
        self.assertEqual(val[1][:6], ["Alpha Medical SA", "CH", "MedTech", "Dec 2021", "Seed", "100,000"])
        self.assertEqual(val[2][3:6], ["Nov 2026", "Series A", "50,000"])
        self.assertEqual(val[3][0], "Beta AG")
        self.assertEqual(val[3][7:10], ["10,000", "50,000", "0.62x"])
        self.assertEqual(val[-1][5:10], ["230,000", "340,000", "10,000", "350,000", "1.52x"])
        self.assertIn("Portfolio Valuation (as of 30th June 2026)", paras)
        i = paras.index("Please see below the highlights of some of our portfolio companies.")
        self.assertEqual([p for p in paras[i + 1:] if p][:4], ["▪  Alpha Medical", "Catheters for kids",
                                                              "Alpha did well.", "More news."])
        self.assertNotIn("Old Co text.", joined)
        self.assertIn("Disclaimer", paras)
        self.assertIn("Q4 2026", paras)

    def test_template_without_the_headings_is_refused(self):
        self.make_fund()
        report = start_report(self.fund, D(2026, 12, 31))
        doc = WordDocument()
        doc.add_paragraph("Investor Report | Q3 2026")
        out = BytesIO()
        doc.save(out)
        with self.assertRaises(report_docx.TemplateError):
            report_docx.build(report, BytesIO(out.getvalue()))


class PageTests(FundReportMixin, TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.make_fund()

    def test_start_edit_draft_and_download(self):
        self.assertContains(self.client.get("/fund-reports/"), "Lake Geneva Ventures 1")
        with mock.patch("django.utils.timezone.localdate", return_value=D(2027, 1, 10)):
            response = self.client.post("/fund-reports/start/", {"fund": self.fund.pk})
        report = FundReport.objects.get()
        self.assertEqual(report.period_end, D(2026, 12, 31))
        url = f"/fund-reports/{report.pk}/"
        self.assertRedirects(response, url)
        page = self.client.get(url)
        self.assertContains(page, "Alpha Medical SA")
        self.assertContains(page, "Upload the Word file of the previous investor report")
        alpha = report.sections.get(company=self.alpha)
        beta = report.sections.get(company=self.beta)
        self.client.post(url, {"executive_summary": "Hello.", "highlights": "", f"s{alpha.pk}-include": "on",
                               f"s{alpha.pk}-body": "Text.", f"s{alpha.pk}-tagline": "Tag", f"s{alpha.pk}-position": "1",
                               "draft": str(beta.pk)})
        alpha.refresh_from_db()
        self.assertEqual((alpha.include, alpha.body, alpha.position), (True, "Text.", 1))
        job = AiJob.objects.get(kind="report_update")
        self.assertEqual(job.params["section"], beta.pk)

        # Without a template the download explains what to do; with one it returns the Word file.
        self.assertRedirects(self.client.get(url + "word/"), url)
        upload = ContentFile(template_docx(), name="LGV_Q3_2026.docx")
        self.client.post(url + "template/", {"template": upload})
        self.fund.refresh_from_db()
        self.assertTrue(self.fund.report_template)
        response = self.client.get(url + "word/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("LGV1_Q4_2026_Investor_Report.docx", response["Content-Disposition"])
        paras, _tables, _doc = texts(response.content)
        self.assertIn("Hello.", paras)

    def test_claude_drafts_from_the_reports_of_the_quarter(self):
        report = start_report(self.fund, D(2026, 12, 31))
        section = report.sections.get(company=self.alpha)
        make_document(self.alpha, "q4.pdf", tiny_pdf("Q4 report"), title="Q4 report", category="investor_report",
                      document_date=D(2027, 1, 15))
        make_document(self.alpha, "old.pdf", tiny_pdf("Q1 report"), title="Q1 report", category="investor_report",
                      document_date=D(2026, 3, 31))
        job = jobs.queue_report_update(section, self.user)
        draft = CompanyUpdateDraft(tagline="Ignored, a tagline exists", paragraphs=["P1.", "P2."],
                                   highlight="Alpha Medical signed a distributor.", caveats="")
        with mock.patch.object(claude, "draft_company_update",
                               return_value=(draft, claude.Usage(1000, 200), [])) as m:
            jobs.run_job(job)
        self.assertEqual(job.status, "done", job.error)
        titles = [d["title"] for d in m.call_args.args[2]]
        self.assertEqual(len(titles), 1)
        self.assertTrue(titles[0].startswith("Q4 report"))
        section.refresh_from_db()
        self.assertEqual((section.body, section.include, section.tagline), ("P1.\n\nP2.", True, "Catheters for kids"))
        self.assertEqual(section.highlight, "Alpha Medical signed a distributor.")
