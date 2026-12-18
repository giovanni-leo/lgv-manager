"""The task engine: tasks by hand, and the rule that makes and closes the periodic report tasks."""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import Company, Investment, Task
from core.services import tasks as engine

from .test_auth import verified_client
from .test_documents import make_document, tiny_pdf

TODAY = date(2026, 12, 19)            # the latest quarter that ended: Q3 2026 (2026-09-30)


class ReportRuleTests(TestCase):
    def setUp(self):
        self.co = Company.objects.create(name="NeuroPath SA", status="portfolio")
        from . import factories as f

        f.buy(f.entity(), f.share_class(self.co, "Series A"), 1000, date(2025, 1, 10), "100000")

    def report_tasks(self):
        return list(Task.objects.filter(rule="report").order_by("id"))

    def test_made_once_closed_when_the_report_arrives(self):
        engine.sync(TODAY)
        engine.sync(TODAY)                                           # again: still one task
        [task] = self.report_tasks()
        self.assertEqual((task.title, task.due_on, task.status), ("Q3 2026 report from NeuroPath SA",
                                                                 date(2026, 10, 30), "open"))
        make_document(self.co, "q3.pdf", tiny_pdf("Q3 report"), category="investor_report",
                      document_date=date(2026, 10, 20), title="Q3 2026 investor report")
        engine.sync(TODAY)
        task.refresh_from_db()
        self.assertEqual((task.status, task.close_note), ("done", "Report received: Q3 2026 investor report"))
        engine.sync(TODAY + timedelta(days=5))
        self.assertEqual(len(self.report_tasks()), 1)                  # not made again

    def test_not_expected_stays_and_settings(self):
        engine.sync(TODAY)
        [task] = self.report_tasks()
        engine.close(task, Task.Status.NOT_NEEDED, note="Merged with the annual report")
        engine.sync(TODAY)
        self.assertEqual([t.status for t in self.report_tasks()], ["not_needed"])
        from core.services.reports import report_status

        self.assertEqual(report_status(self.co, TODAY).state, "not_expected")
        # Days to report of the company: the due date follows.
        Company.objects.filter(pk=self.co.pk).update(report_days=120)
        engine.reopen(task)
        engine.sync(TODAY)
        task.refresh_from_db()
        self.assertEqual(task.due_on, date(2027, 1, 28))
        # A company that sends no periodic reports: its open task closes, none is made.
        Company.objects.filter(pk=self.co.pk).update(reporting_frequency="none")
        engine.sync(TODAY)
        task.refresh_from_db()
        self.assertEqual(task.status, "not_needed")
        self.assertIsNone(report_status(Company.objects.get(pk=self.co.pk), TODAY))

    def test_no_report_before_the_first_investment(self):
        Investment.objects.filter(company=self.co).update(invest_date=date(2026, 11, 5))
        engine.sync(TODAY)
        self.assertEqual(self.report_tasks(), [])

    def test_request_sent_snoozes_and_received_closes(self):
        admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, admin)
        engine.sync()
        task = Task.objects.get(rule="report")
        self.client.post(f"/companies/{self.co.pk}/report-request/mark/", {"action": "sent",
                                                                            "period": task.key[-10:]})
        task.refresh_from_db()
        self.assertTrue(task.snoozed())                                # back when the answer is late
        self.client.post(f"/tasks/{task.pk}/done/", {"next": "/"})
        task.refresh_from_db()
        self.assertEqual(task.status, "done")
        from core.services.reports import report_status

        self.assertEqual(report_status(self.co, date.today(), date.fromisoformat(task.key[-10:])).state, "received")


class TaskPagesTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.admin)
        self.co = Company.objects.create(name="NeuroPath SA", status="portfolio")

    def test_add_snooze_done_and_where_tasks_show(self):
        due = date.today() + timedelta(days=3)
        self.client.post("/tasks/add/", {"title": "Sign the waiver", "kind": "sign", "due_on": due,
                                         "company": self.co.pk, "next": "/"})
        task = Task.objects.get(title="Sign the waiver")
        self.assertEqual((task.created_by, task.fund), (self.admin, None))
        todo = self.client.get("/").content.decode().split('class="todo-list')[1].split("</ul>")[0]
        self.assertIn("Sign the waiver", todo)
        self.assertContains(self.client.get(f"/companies/{self.co.pk}/"), "Sign the waiver")
        self.client.post(f"/tasks/{task.pk}/snooze/", {"days": "7", "next": "/"})
        task.refresh_from_db()
        self.assertEqual(task.snoozed_until, date.today() + timedelta(days=7))
        todo = self.client.get("/").content.decode().split('class="todo-list')
        self.assertFalse(len(todo) > 1 and "Sign the waiver" in todo[1].split("</ul>")[0])   # hidden while snoozed
        self.assertContains(self.client.get("/tasks/", {"show": "snoozed"}), "Sign the waiver")
        self.client.post(f"/tasks/{task.pk}/done/", {"next": "/tasks/"})
        task.refresh_from_db()
        self.assertEqual((task.status, task.closed_by), ("done", self.admin))
        self.assertContains(self.client.get("/tasks/", {"show": "closed"}), "Sign the waiver")
        self.client.post(f"/tasks/{task.pk}/reopen/", {"next": "/tasks/"})
        task.refresh_from_db()
        self.assertEqual(task.status, "open")

    def test_viewer_sees_but_cannot_act(self):
        from core.roles import assign_role

        Task.objects.create(title="Pay the Series C", kind="payment", company=self.co)
        viewer = User.objects.create_user("v", "v@example.com", "a-long-test-password")
        assign_role(viewer, "viewer")
        verified_client(self.client, viewer)
        page = self.client.get("/tasks/")
        self.assertContains(page, "Pay the Series C")
        self.assertNotContains(page, "✓ Done")
        task = Task.objects.get(title="Pay the Series C")
        self.assertEqual(self.client.post(f"/tasks/{task.pk}/done/").status_code, 403)
