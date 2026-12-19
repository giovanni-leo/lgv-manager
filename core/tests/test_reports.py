"""Champion of a company and the periodic report requests."""

from datetime import date
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import Company, Contact, Deal, Document, ReportRequest
from core.services.reports import last_period_end, report_status, request_text

from .test_auth import verified_client

D = date


class PeriodTests(TestCase):
    def test_last_period_end(self):
        self.assertEqual(last_period_end(D(2026, 12, 8)), D(2026, 9, 30))
        self.assertEqual(last_period_end(D(2026, 10, 1)), D(2026, 9, 30))
        self.assertEqual(last_period_end(D(2026, 1, 15)), D(2025, 12, 31))
        self.assertEqual(last_period_end(D(2026, 3, 31)), D(2025, 12, 31))
        self.assertEqual(last_period_end(D(2026, 12, 8), "monthly"), D(2026, 11, 30))
        self.assertEqual(last_period_end(D(2026, 12, 8), "semiannual"), D(2026, 6, 30))
        self.assertEqual(last_period_end(D(2026, 12, 8), "annual"), D(2025, 12, 31))


class StatusTests(TestCase):
    def setUp(self):
        self.co = Company.objects.create(name="Laza", status="portfolio")
        Contact.objects.create(full_name="Anna Rossi", email="anna@laza.example", role="CEO", company=self.co)
        Contact.objects.create(full_name="Bob Advisor", email="bob@example.com", role="Advisor", company=self.co)

    def test_states_through_the_quarter(self):
        self.assertEqual(report_status(self.co, D(2026, 10, 5)).state, "to_request")
        ReportRequest.objects.create(company=self.co, period_end=D(2026, 9, 30), sent_on=D(2026, 10, 5))
        self.assertEqual(report_status(self.co, D(2026, 10, 10)).state, "requested")
        self.assertEqual(report_status(self.co, D(2026, 10, 25)).state, "follow_up")
        st = report_status(self.co, D(2026, 11, 2))
        self.assertEqual((st.state, st.due_on), ("overdue", D(2026, 10, 30)))
        Document.objects.create(company=self.co, category="investor_report", title="Q3 report",
                                original_filename="q3.pdf", file="x/q3.pdf", sha256="0" * 64,
                                document_date=D(2026, 9, 30))
        self.assertEqual(report_status(self.co, D(2026, 11, 2)).state, "received")

    def test_old_report_does_not_count(self):
        Document.objects.create(company=self.co, category="investor_report", title="Q2 report",
                                original_filename="q2.pdf", file="x/q2.pdf", sha256="1" * 64,
                                document_date=D(2026, 6, 30))
        self.assertEqual(report_status(self.co, D(2026, 11, 2)).state, "overdue")

    def test_request_goes_to_the_ceo(self):
        user = User.objects.create_user("giovanni", first_name="Giovanni", last_name="Leo")
        mail = request_text(report_status(self.co, D(2026, 10, 5)), user)
        self.assertEqual([p.email for p in mail["to"]], ["anna@laza.example"])
        self.assertIn("Dear Anna,", mail["body"])
        self.assertIn("Q3 2026", mail["subject"])
        self.assertIn("2026-10-30", mail["body"])
        self.assertTrue(mail["body"].rstrip().endswith("Giovanni Leo"))
        self.assertTrue(mail["mailto"].startswith("mailto:anna@laza.example?subject="))


class PageTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.user)
        self.co = Company.objects.create(name="Laza", status="portfolio")

    def test_reports_page_request_and_mark(self):
        page = self.client.get("/reports/")
        self.assertContains(page, "All portfolio companies")
        self.assertContains(page, "Laza")
        self.assertContains(self.client.get(f"/companies/{self.co.pk}/report-request/"), "Open in my mail program")
        self.client.post(f"/companies/{self.co.pk}/report-request/mark/", {"action": "sent"})
        req = ReportRequest.objects.get(company=self.co)
        self.assertEqual(req.sent_by, self.user)
        self.assertIsNotNone(req.sent_on)
        self.client.post(f"/companies/{self.co.pk}/report-request/mark/", {"action": "received"})
        req.refresh_from_db()
        self.assertIsNotNone(req.received_on)
        response = self.client.post(f"/companies/{self.co.pk}/report-request/mark/",
                                    {"action": "sent", "next": "https://evil.example/"})
        self.assertEqual(response["Location"], "/reports/")

    def test_home_lists_my_report_tasks(self):
        with mock.patch("django.utils.timezone.localdate", return_value=D(2026, 10, 5)):
            self.assertContains(self.client.get("/"), "Laza")

    def test_report_is_a_task_not_in_governance(self):
        with mock.patch("django.utils.timezone.localdate", return_value=D(2026, 11, 5)):
            page = self.client.get(f"/companies/{self.co.pk}/").content.decode()
        governance = page.split('id="company-%d-governance"' % self.co.pk)[1].split("</section>")[0]
        self.assertNotIn("Q3 2026 report", governance)                  # only once on the page: in Tasks
        tasks = page.split('id="tasks-card"')[1].split("</section>")[0]
        self.assertIn("Q3 2026 report", tasks)
        self.assertIn(f"/companies/{self.co.pk}/report-request/", tasks)
        self.assertNotIn("Champion", page)
        head = page.split('<dl class="kpis">')[0]
        self.assertNotIn("Q3 2026 report", head)                     # not in the header any more
