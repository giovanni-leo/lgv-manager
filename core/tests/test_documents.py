"""Document folders, text extraction and the Documents page."""

import io
from datetime import date

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.test import TestCase

from core.models import Company, Document, DocumentFolder
from core.roles import assign_role
from core.services.doc_text import extract_text

from .test_auth import verified_client


def tiny_pdf(text):
    """A one-page PDF whose text can be read back."""
    content = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
               b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
               b"/Resources << /Font << /F1 5 0 R >> >> >>",
               b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
               b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref)


def tiny_docx(text):
    from docx import Document as Word

    doc = Word()
    doc.add_paragraph(text)
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text, table.rows[0].cells[1].text = "Cash", "1'200'000"
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def make_document(company, name, data, **kwargs):
    doc = Document(company=company, **kwargs)
    doc.file = ContentFile(data, name=name)
    doc.save()
    return doc


class TextExtractionTests(TestCase):
    def test_pdf_docx_and_text(self):
        self.assertIn("Annual general meeting", extract_text(tiny_pdf("Annual general meeting 2026"), "a.pdf"))
        text = extract_text(tiny_docx("Board minutes of March"), "b.docx")
        self.assertIn("Board minutes of March", text)
        self.assertIn("Cash | 1'200'000", text)
        self.assertEqual(extract_text(b"plain  words\nhere", "c.txt"), "plain words here")

    def test_unreadable_files_give_nothing(self):
        self.assertIsNone(extract_text(b"%PDF-broken", "a.pdf"))
        self.assertIsNone(extract_text(b"\x89PNG....", "logo.png"))
        self.assertIsNone(extract_text(b"", "a.pdf"))

    def test_upload_fills_the_searchable_text(self):
        co = Company.objects.create(name="NeuroPath SA")
        doc = make_document(co, "report.pdf", tiny_pdf("Quarterly report cash runway"))
        self.assertIn("cash runway", doc.extracted_text)
        broken = make_document(co, "scan.pdf", b"%PDF-1.4 not really")
        self.assertIsNone(broken.extracted_text)        # still saved


class DocumentsPageTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.admin)
        self.field = Company.objects.create(name="Field Medical")
        self.neuro = Company.objects.create(name="NeuroPath SA")
        self.folder = DocumentFolder.objects.create(company=self.field, name="Series B")
        self.spa = make_document(self.field, "spa.pdf", tiny_pdf("Series B Preferred Stock Purchase Agreement"),
                                 title="Stock purchase agreement", category="subscription", folder=self.folder,
                                 document_date=date(2025, 6, 20))
        self.charter = make_document(self.field, "coi.docx", tiny_docx("Liquidation preference non participating"),
                                     title="Certificate of incorporation", category="charter", folder=self.folder,
                                     document_date=date(2025, 6, 20))
        self.report = make_document(self.neuro, "q1.pdf", tiny_pdf("Quarterly report cash runway 14 months"),
                                    title="Q1 report", category="investor_report", document_date=date(2026, 4, 30))

    def titles(self, **params):
        page = self.client.get("/documents/", params)
        self.assertEqual(page.status_code, 200)
        return [d.title for d in page.context["page"]]

    def test_search_inside_the_files(self):
        self.assertEqual(self.titles(q="runway"), ["Q1 report"])
        self.assertEqual(self.titles(q="liquidation preference"), ["Certificate of incorporation"])
        self.assertEqual(self.titles(q="purchase agreement"), ["Stock purchase agreement"])
        self.assertEqual(self.titles(q="nothing like this"), [])
        page = self.client.get("/documents/", {"q": "runway"})
        self.assertContains(page, "<mark>runway</mark>", html=False)

    def test_search_finds_title_and_file_name_even_without_text(self):
        make_document(self.neuro, "scanned-board-pack.pdf", b"%PDF-1.4 image only", title="Scan 7")
        self.assertEqual(self.titles(q="scanned-board"), ["Scan 7"])

    def test_filters(self):
        self.assertEqual(sorted(self.titles(company=self.field.pk)),
                         ["Certificate of incorporation", "Stock purchase agreement"])
        self.assertEqual(self.titles(category="investor_report"), ["Q1 report"])
        self.assertEqual(sorted(self.titles(folder=self.folder.pk)),
                         ["Certificate of incorporation", "Stock purchase agreement"])
        self.assertEqual(self.titles(year=2026), ["Q1 report"])
        self.assertEqual(self.titles(company=self.neuro.pk, q="runway", year=2026), ["Q1 report"])
        self.assertEqual(self.titles(company=self.field.pk, q="runway"), [])
        self.assertEqual(len(self.titles()), 3)
        self.assertEqual(len(self.titles(company="abc", year="x")), 3)       # bad input is ignored

    def test_snippet_is_escaped(self):
        make_document(self.neuro, "x.txt", b"Look <script>alert(1)</script> runway here", title="Hostile")
        page = self.client.get("/documents/", {"q": "runway"})
        self.assertNotContains(page, "<script>alert")          # stripped by the database or escaped by us
        self.assertContains(page, "<mark>runway</mark>")

    def test_company_card_groups_documents_by_folder(self):
        page = self.client.get(f"/companies/{self.field.pk}/")
        self.assertContains(page, "📁 Series B")
        self.assertContains(page, "Stock purchase agreement")
        self.assertContains(page, f"/documents/?company={self.field.pk}")
        loose = make_document(self.field, "loose.txt", b"x", title="Loose note")
        self.assertContains(self.client.get(f"/companies/{self.field.pk}/"), "Loose note")
        self.assertEqual(loose.folder, None)

    def test_folder_deleted_keeps_documents(self):
        self.folder.delete()
        self.spa.refresh_from_db()
        self.assertIsNone(self.spa.folder)

    def test_menu_and_permissions(self):
        self.assertContains(self.client.get("/"), 'href="/documents/"')
        outsider = User.objects.create_user("o", "o@example.com", "a-long-test-password")
        verified_client(self.client, outsider)
        self.assertEqual(self.client.get("/documents/").status_code, 403)
        assign_role(outsider, "viewer")
        verified_client(self.client, outsider)
        self.assertEqual(self.client.get("/documents/").status_code, 200)


class DocumentsBrowserTests(DocumentsPageTests):
    """Tags | list | preview, and questions to Claude."""

    def test_tags_list_and_preview(self):
        page = self.client.get("/documents/", {"company": self.field.pk})
        tags = {t["label"]: t["count"] for t in page.context["tags"]}
        self.assertEqual(tags, {"All documents": 2, "Subscription agreement": 1,
                                "Charter / certificate of incorporation": 1})
        self.assertContains(page, "📁 Series B")
        page = self.client.get("/documents/", {"company": self.field.pk, "doc": self.spa.pk})
        self.assertContains(page, f'src="/documents/{self.spa.pk}/pdf/#view=FitH"')
        pdf = self.client.get(f"/documents/{self.spa.pk}/pdf/")
        self.assertEqual((pdf.status_code, pdf["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(pdf["Content-Disposition"].startswith("inline"))
        panel = self.client.get(f"/documents/{self.charter.pk}/view/")
        self.assertContains(panel, "Certificate of incorporation")
        self.assertContains(panel, f"/documents/{self.charter.pk}/pdf/")        # Word: through a PDF copy

    def test_word_file_is_shown_through_a_pdf_copy(self):
        import shutil

        if not shutil.which("soffice"):
            self.skipTest("LibreOffice is not installed here")
        response = self.client.get(f"/documents/{self.charter.pk}/pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content)[:5], b"%PDF-")
        self.charter.refresh_from_db()
        self.assertTrue(self.charter.preview.name.endswith(".pdf"))

    def test_ask_claude_about_the_ticked_documents(self):
        from unittest import mock

        from django.test import override_settings

        from core.ai import claude, jobs
        from core.ai.schemas import DocumentAnswer
        from core.models import AiJob

        with override_settings(AI_ENABLED=True):
            response = self.client.post("/documents/ask/", {"q": "What preference do the shares have?",
                                                            "company": self.field.pk, "doc_ids": [self.charter.pk]})
        job = AiJob.objects.get(kind="document_question")
        self.assertEqual(job.params["documents"], [self.charter.pk])
        self.assertIn(f"ask={job.pk}", response["Location"])
        answer = DocumentAnswer(answer="1x non participating (Certificate of incorporation).",
                                document_ids=[self.charter.pk, 99999])
        with mock.patch.object(claude, "answer_from_documents",
                               return_value=(answer, claude.Usage(100, 20), [])) as m:
            jobs.run_job(jobs.claim_next_job())
        job.refresh_from_db()
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual(m.call_args.args[2][0]["id"], self.charter.pk)            # sent as a file
        self.assertEqual(job.params["cited"], [self.charter.pk])                   # unknown ids dropped
        page = self.client.get(response["Location"])
        self.assertContains(page, "1x non participating")
        self.assertContains(page, f'hx-get="/documents/{self.charter.pk}/view/"')

    def test_question_without_selection_searches_the_text(self):
        from unittest import mock

        from core.ai import claude, jobs
        from core.ai.schemas import DocumentAnswer

        job = jobs.queue_document_question("How long is the runway?", self.admin)
        with mock.patch.object(claude, "plan_document_search", return_value=(["runway"], claude.Usage())), \
                mock.patch.object(claude, "answer_from_documents",
                                  return_value=(DocumentAnswer(answer="14 months.", document_ids=[self.report.pk]),
                                                claude.Usage(), [])) as m:
            jobs.run_job(job)
        self.assertEqual(job.status, "done", job.error)
        self.assertEqual([t[0] for t in m.call_args.args[1]], [self.report.pk])
        self.assertEqual(job.summary, "14 months.")


def tiny_xlsx():
    import io

    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Summary Cap Table"
    sheet.append(["Class", "Shares", "Price"])
    sheet.append(["Series B-1 Preferred", 17855941, 1.7788])
    sheet.append([])
    sheet.append(["Date", None, None])
    book.create_sheet("Investors").append(["Efficient Frontier Holding SA", 337307, 600000])
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


class SpreadsheetTests(TestCase):
    def test_excel_text_is_extracted(self):
        text = extract_text(tiny_xlsx(), "cap.xlsx")
        self.assertIn("== Sheet: Summary Cap Table ==", text)
        self.assertIn("Series B-1 Preferred 17855941 1.7788", text.replace(" | ", " "))
        self.assertIn("Efficient Frontier Holding SA | 337307 | 600000", extract_text(tiny_xlsx(), "cap.xlsx", compact=False))
        self.assertIsNone(extract_text(b"not a workbook", "broken.xlsx"))

    def test_excel_is_searchable_and_readable_for_the_cap_table(self):
        from core.ai import claude

        co = Company.objects.create(name="AdvNanoT")
        doc = make_document(co, "cap.xlsx", tiny_xlsx(), title="Pro forma cap table")
        self.assertIn("17855941", doc.extracted_text)
        blocks, notes = claude._document_blocks([{"title": doc.title, "filename": "cap.xlsx",
                                                  "mime_type": doc.mime_type, "data": tiny_xlsx()}])
        self.assertEqual(notes, [])
        self.assertIn("Series B-1 Preferred | 17855941 | 1.7788", blocks[0]["text"])
        mail_blocks, mail_notes = claude._attachment_blocks([{"filename": "cap.xlsx", "mime_type": doc.mime_type,
                                                              "data": tiny_xlsx()}])
        self.assertEqual(mail_notes, [])
        self.assertIn("17855941", mail_blocks[0]["source"]["data"])

    def test_unreadable_type_is_named_in_the_message(self):
        from core.ai import claude

        with self.assertRaisesMessage(claude.AiError, "(.zip:"):
            from unittest import mock

            with mock.patch.object(claude, "get_client"):
                claude.read_cap_table("X", [], [{"title": "Archive", "filename": "a.zip",
                                                 "mime_type": "application/zip", "data": b"PK"}])


class PreviewStateTests(DocumentsPageTests):
    def test_not_yet_converted_is_not_a_failure(self):
        from core.services import office

        panel = self.client.get(f"/documents/{self.charter.pk}/view/")
        self.assertNotContains(panel, "could not be converted")
        self.assertEqual([d.pk for d in office.pending()], [self.charter.pk])
        Document.objects.filter(pk=self.charter.pk).update(preview_failed=True)
        self.assertContains(self.client.get(f"/documents/{self.charter.pk}/view/"), "could not be converted")
        self.assertEqual(office.pending(), [])


class SearchScopeTests(DocumentsPageTests):
    def test_search_only_in_the_ticked_documents(self):
        page = self.client.get("/documents/", {"q": "dividend agreement"})
        self.assertEqual([d.title for d in page.context["page"]], [])            # every word must be in one document
        titles = lambda **p: sorted(d.title for d in self.client.get("/documents/", p).context["page"])
        self.assertEqual(titles(q="purchas"), ["Stock purchase agreement"])
        self.assertEqual(titles(q="report", doc_ids=[self.spa.pk]), [])          # only the ticked one is searched
        self.assertEqual(titles(q="report"), ["Q1 report"])
        page = self.client.get("/documents/", {"doc_ids": [self.spa.pk]})
        self.assertContains(page, f'value="{self.spa.pk}" form="doc-form" hidden checked')   # stays ticked

    def test_claude_gets_the_listed_folder_too(self):
        from django.test import override_settings

        from core.models import AiJob

        with override_settings(AI_ENABLED=True):
            self.client.post("/documents/ask/", {"q": "What preference?", "company": self.field.pk,
                                                 "folder": self.folder.pk})
        job = AiJob.objects.get(kind="document_question")
        self.assertEqual((job.company, job.params["folder"]), (self.field, str(self.folder.pk)))


class DropUploadTests(DocumentsPageTests):
    def post(self, name, data, **fields):
        from django.core.files.uploadedfile import SimpleUploadedFile

        return self.client.post("/documents/upload/", {"file": SimpleUploadedFile(name, data), **fields})

    def test_files_and_folders_dropped_on_the_page(self):
        # Company and tag both chosen: filed at once.
        r = self.post("deck.pdf", tiny_pdf("Pitch deck 2026"), company=self.neuro.pk, category="pitch_deck",
                      relpath="deck.pdf")
        doc = Document.objects.get(pk=r.json()["id"])
        self.assertEqual((doc.company, doc.category, doc.folder, doc.title, doc.review_status),
                         (self.neuro, "pitch_deck", None, "deck", None))
        # A dropped folder becomes a folder of the company, sub-folders included.
        r = self.post("sha.pdf", tiny_pdf("Shareholders agreement"), company=self.neuro.pk, category="legal",
                      relpath="Series A/Legal/sha.pdf")
        self.assertEqual(Document.objects.get(pk=r.json()["id"]).folder.name, "Series A / Legal")
        # Only the company: it waits in To verify, the company counting as certain.
        r = self.post("term.pdf", tiny_pdf("Term sheet Series C"), company=self.field.pk, relpath="term.pdf",
                      folder=self.folder.pk)
        self.assertTrue(r.json()["pending"])
        doc = Document.objects.get(pk=r.json()["id"])
        self.assertEqual((doc.company, doc.suggested_company, doc.company_confidence, doc.suggested_category),
                         (None, self.field, 1.0, "term_sheet"))
        # The same file again: kept once.
        r = self.post("again.pdf", tiny_pdf("Term sheet Series C"), company=self.field.pk, relpath="again.pdf")
        self.assertIn("already in To verify", r.json()["skipped"])
        r = self.post("again.pdf", tiny_pdf("Pitch deck 2026"), relpath="again.pdf")
        self.assertIn("already for NeuroPath SA", r.json()["skipped"])

    def test_upload_needs_the_right(self):
        reader = User.objects.create_user("r", "r@example.com", "a-long-test-password")
        assign_role(reader, "viewer")
        verified_client(self.client, reader)
        self.assertEqual(self.post("x.pdf", tiny_pdf("x"), company=self.field.pk).status_code, 403)
        self.assertNotContains(self.client.get("/documents/"), 'id="dropzone"')

    def test_page_offers_the_drop_zone(self):
        page = self.client.get("/documents/")
        self.assertContains(page, 'id="dropzone"')
        self.assertContains(page, "Drop files or folders here")
        self.assertContains(page, f'data-drop-category="investor_report"')
        page = self.client.get("/documents/", {"company": self.field.pk})
        self.assertContains(page, f'data-company="{self.field.pk}"')
        self.assertContains(page, f'data-drop-folder="{self.folder.pk}"')


class QuestionHistoryTests(DocumentsPageTests):
    def test_questions_are_kept_with_their_cost(self):
        from django.test import override_settings

        from core.ai import jobs
        from core.models import AiJob

        with override_settings(AI_PRICE_INPUT_PER_MTOK=4, AI_PRICE_OUTPUT_PER_MTOK=20, AI_PRICE_PER_WEB_SEARCH=0.01):
            job = jobs.queue_document_question("How long is the runway?", self.admin, company=self.neuro)
            AiJob.objects.filter(pk=job.pk).update(status="done", summary="14 months.", input_tokens=100_000,
                                                   output_tokens=10_000, params={**job.params, "read": 1})
            AiJob.objects.create(kind="web_research", company=self.field, input_tokens=1_000_000, web_searches=10)
            page = self.client.get("/documents/questions/")
            self.assertContains(page, "How long is the runway?")
            self.assertContains(page, "14 months.")
            self.assertContains(page, "$ 0.60")                            # 0.4 + 0.2 for the question
            totals = dict(page.context["totals"])["All time"]
            self.assertAlmostEqual(totals["cost"], 0.6 + 4.1)              # all Claude work: the research too
            self.assertEqual(totals["questions"], 1)
            self.assertIn(f"ask={job.pk}", page.context["page"][0].url)
            self.assertEqual(len(self.client.get("/documents/questions/", {"q": "nothing"}).context["page"]), 0)
            # Removed from the list, still counted.
            self.client.post(f"/documents/questions/{job.pk}/remove/")
            page = self.client.get("/documents/questions/")
            self.assertNotContains(page, "How long is the runway?")
            self.assertEqual(dict(page.context["totals"])["All time"]["questions"], 1)

    def test_other_peoples_questions_are_not_listed(self):
        from core.ai import jobs

        other = User.objects.create_superuser("o", "o@example.com", "a-long-test-password")
        job = jobs.queue_document_question("Secret question?", other)
        self.assertNotContains(self.client.get("/documents/questions/"), "Secret question?")
        self.client.post(f"/documents/questions/{job.pk}/remove/")
        job.refresh_from_db()
        self.assertTrue(job.in_history)


class QuestionFundTests(TestCase):
    def test_a_question_on_all_companies_stays_in_its_fund(self):
        from core.ai import jobs
        from core.models import AiJob, InvestingEntity
        from core.scoping import in_fund

        a = InvestingEntity.objects.create(name="Fund A", code="A", kind="fund")
        b = InvestingEntity.objects.create(name="Fund B", code="B", kind="fund")
        user = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        with in_fund(a):
            job = jobs.queue_document_question("Anything?", user)
        self.assertEqual(job.fund, a)
        self.assertEqual(jobs.job_fund(job), a)
        with self.settings(FUND_SCOPE_INCLUDE_UNASSIGNED=False):
            with in_fund(a):
                self.assertTrue(AiJob.objects.filter(pk=job.pk).exists())
            with in_fund(b):
                self.assertFalse(AiJob.objects.filter(pk=job.pk).exists())


class ToVerifyTests(DocumentsPageTests):
    """New files wait in To verify with a suggested company and tag (without Claude: from the names)."""

    def drop(self, name, data, **fields):
        from django.core.files.uploadedfile import SimpleUploadedFile

        r = self.client.post("/documents/upload/", {"file": SimpleUploadedFile(name, data), "relpath": name,
                                                    **fields})
        return Document.objects.get(pk=r.json()["id"])

    def test_suggestion_from_the_names_and_filing(self):
        doc = self.drop("NeuroPath/Board/minutes.pdf", tiny_pdf("Minutes of the board meeting of NeuroPath SA"))
        self.assertEqual((doc.review_status, doc.company, doc.suggested_company, doc.suggested_category),
                         ("pending", None, self.neuro, "board_minutes"))
        self.assertEqual(doc.company_confidence, 0.8)                   # in the folder name
        page = self.client.get("/documents/", {"review": 1})
        self.assertEqual([d.pk for d in page.context["page"]], [doc.pk])
        self.assertContains(page, "conf-medium")
        self.assertNotIn(doc.pk, [d.pk for d in self.client.get("/documents/").context["page"]])   # not filed yet
        self.assertEqual(page.context["to_verify"]["count"], 1)
        preview = self.client.get(f"/documents/{doc.pk}/view/")
        self.assertContains(preview, f'<option value="{self.neuro.pk}" selected>')
        # File it as suggested: the folder below the company's own name, and the suggestion counted as right.
        self.client.post("/documents/file-suggested/", {"doc_ids": [doc.pk]})
        doc.refresh_from_db()
        self.assertEqual((doc.review_status, doc.company, doc.category, doc.folder.name, doc.suggestion_accepted),
                         (None, self.neuro, "board_minutes", "Board", True))

    def test_choosing_another_company_and_deleting(self):
        doc = self.drop("scan.pdf", tiny_pdf("Unrelated letter"))
        self.assertEqual((doc.suggested_company, doc.suggested_category), (None, "other"))
        r = self.client.post(f"/documents/{doc.pk}/file/", {"company": self.field.pk, "category": "legal",
                                                             "title": "Letter from the lawyers",
                                                             "document_date": "2026-03-01"})
        self.assertEqual(r.status_code, 302)
        doc.refresh_from_db()
        self.assertEqual((doc.company, doc.category, doc.title, str(doc.document_date), doc.suggestion_accepted),
                         (self.field, "legal", "Letter from the lawyers", "2026-03-01", False))
        other = self.drop("other.pdf", tiny_pdf("Another letter"))
        self.client.post("/documents/trash/", {"doc_ids": [other.pk]})
        self.assertFalse(Document.objects.filter(pk=other.pk).exists())
        self.assertTrue(Document.with_trash.filter(pk=other.pk).exists())          # in the trash

    def test_automatic_filing_and_settings(self):
        from core.services import filing

        self.client.post("/settings/", {"auto_file": "on", "auto_threshold": "70"})
        self.assertEqual(filing.get_settings(), {"auto_file": True, "auto_threshold": 0.7})
        doc = self.drop("NeuroPath/Q2 investor report.pdf", tiny_pdf("Investor update NeuroPath"))
        self.assertEqual((doc.review_status, doc.company, doc.category), ("auto", self.neuro, "investor_report"))
        weak = self.drop("letter.pdf", tiny_pdf("A letter mentioning NeuroPath SA"))      # 0.6 in the text only
        self.assertEqual(weak.review_status, "pending")
        self.assertContains(self.client.get("/settings/"), "Filing new documents")
        self.assertContains(self.client.get("/"), "1 document to verify")

    def test_claude_suggestion(self):
        from unittest import mock

        from django.test import override_settings

        from core.ai import claude, jobs
        from core.ai.schemas import FilingSuggestion

        with override_settings(AI_ENABLED=True):
            doc = self.drop("x.pdf", tiny_pdf("Quarterly report"))
        self.assertEqual(doc.suggestion_status, "queued")
        with override_settings(AI_ENABLED=True):
            self.client.post("/documents/ask/", {"q": "a question"})  # a question goes before the filing job
        answer = FilingSuggestion(company_id=self.field.pk, company_confidence=0.7, category="investor_report",
                                  category_confidence=0.95, title="Q1 2026 report", document_date="2026-03-31",
                                  reason="Field Medical letterhead.")
        with mock.patch.object(claude, "suggest_filing", return_value=(answer, claude.Usage(1000, 100))) as m:
            self.assertEqual(jobs.claim_next_job().kind, "document_question")
            jobs.run_job(jobs.claim_next_job())
        self.assertIn((self.field.pk, "Field Medical", []), m.call_args.args[1])
        doc.refresh_from_db()
        self.assertEqual((doc.suggestion_status, doc.suggested_company, doc.company_confidence, doc.suggested_title,
                          doc.review_status), ("done", self.field, 0.7, "Q1 2026 report", "pending"))
        page = self.client.get("/documents/", {"review": 1})
        self.assertContains(page, "Q1 2026 report")
        self.assertContains(page, "70%")


class ThumbnailAndBulkTests(DocumentsPageTests):
    def test_thumbnail_of_a_pdf_and_icon_otherwise(self):
        import shutil

        if not shutil.which("pdftoppm"):
            self.skipTest("poppler is not installed")
        r = self.client.get(f"/documents/{self.spa.pk}/thumb/")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/jpeg"))
        self.assertEqual(b"".join(r.streaming_content)[:2], b"\xff\xd8")
        self.assertEqual(self.client.get(f"/documents/{self.charter.pk}/thumb/").status_code, 404)   # Word, no copy yet
        page = self.client.get("/documents/")
        self.assertContains(page, f'src="/documents/{self.spa.pk}/thumb/"')
        self.assertContains(page, "📝")                                      # the Word file's icon

    def test_give_the_selected_a_tag_and_sort(self):
        self.client.post("/documents/change/", {"doc_ids": [self.spa.pk, self.report.pk], "category": "legal"})
        self.assertEqual(set(Document.objects.filter(category="legal").values_list("pk", flat=True)),
                         {self.spa.pk, self.report.pk})
        page = self.client.get("/documents/", {"sort": "name"})
        self.assertEqual([d.title for d in page.context["page"]],
                         ["Certificate of incorporation", "Q1 report", "Stock purchase agreement"])
        page = self.client.get("/documents/", {"q": "report", "sort": "uploaded"})
        self.assertEqual([d.title for d in page.context["page"]], ["Q1 report"])


class CorrectAndTrashTests(DocumentsPageTests):
    def test_correct_one_document(self):
        other_folder = DocumentFolder.objects.create(company=self.neuro, name="Board")
        r = self.client.post(f"/documents/{self.spa.pk}/details/", {
            "company": self.neuro.pk, "category": "legal", "folder": "none", "title": "SPA (signed)",
            "document_date": "2025-06-21", "next": f"/documents/?doc={self.spa.pk}"})
        self.assertEqual(r["Location"], f"/documents/?doc={self.spa.pk}")
        self.spa.refresh_from_db()
        self.assertEqual((self.spa.company, self.spa.category, self.spa.folder, self.spa.title, str(self.spa.document_date)),
                         (self.neuro, "legal", None, "SPA (signed)", "2025-06-21"))
        # A folder of another company moves the document to that company.
        self.client.post(f"/documents/{self.spa.pk}/details/", {"company": self.neuro.pk, "category": "legal",
                                                                 "folder": self.folder.pk, "title": "SPA",
                                                                 "document_date": ""})
        self.spa.refresh_from_db()
        self.assertEqual((self.spa.company, self.spa.folder, self.spa.document_date), (self.field, self.folder, None))
        page = self.client.get("/documents/", {"doc": self.spa.pk})
        self.assertContains(page, "Correct company, tag, folder, title or date")
        self.assertContains(page, f'<option value="{other_folder.pk}" data-company="{self.neuro.pk}">Board</option>')

    def test_change_several_and_refuse_a_duplicate(self):
        r = self.client.post("/documents/change/", {"doc_ids": [self.spa.pk, self.charter.pk], "company": self.neuro.pk},
                             HTTP_REFERER="http://testserver/documents/?company=%d" % self.field.pk)
        self.assertEqual(r["Location"], f"/documents/?company={self.field.pk}")
        self.assertEqual(set(Document.objects.filter(company=self.neuro).values_list("pk", flat=True)),
                         {self.spa.pk, self.charter.pk, self.report.pk})
        self.assertIsNone(Document.objects.get(pk=self.spa.pk).folder)            # the folder stays with Field
        copy = make_document(self.field, "q1.pdf", tiny_pdf("Quarterly report cash runway 14 months"), title="Copy")
        r = self.client.post("/documents/change/", {"doc_ids": [copy.pk], "company": self.neuro.pk}, follow=True)
        self.assertContains(r, "already has this file")
        self.assertEqual(Document.objects.get(pk=copy.pk).company, self.field)
        self.client.post("/documents/change/", {"doc_ids": [copy.pk], "folder": self.folder.pk})  # drag onto a folder
        self.assertEqual(Document.objects.get(pk=copy.pk).folder, self.folder)

    def test_trash_restore_and_delete_for_good(self):
        from datetime import timedelta

        from django.utils import timezone

        from core.services import trash

        self.client.post("/documents/trash/", {"doc_ids": [self.spa.pk, self.report.pk]})
        listed = lambda **p: sorted(d.title for d in self.client.get("/documents/", p).context["page"])  # noqa: E731
        self.assertEqual(listed(), ["Certificate of incorporation"])
        self.assertEqual(listed(q="runway"), [])                                       # not searchable either
        self.assertEqual(self.field.documents.count(), 1)                              # nor on the company page
        self.assertEqual(listed(trash=1), ["Q1 report", "Stock purchase agreement"])
        page = self.client.get("/documents/", {"trash": 1, "doc": self.spa.pk})
        self.assertContains(page, "In the trash since")
        self.client.post("/documents/restore/", {"doc_ids": [self.spa.pk]})
        self.assertEqual(listed(), ["Certificate of incorporation", "Stock purchase agreement"])
        # The same file uploaded again while a copy is in the trash: the trashed copy goes.
        from django.core.files.uploadedfile import SimpleUploadedFile

        data = tiny_pdf("Quarterly report cash runway 14 months")
        r = self.client.post("/documents/upload/", {"file": SimpleUploadedFile("q1.pdf", data), "company": self.neuro.pk,
                                                    "category": "investor_report", "relpath": "q1.pdf"})
        self.assertNotEqual(r.json()["id"], self.report.pk)
        self.assertFalse(Document.with_trash.filter(pk=self.report.pk).exists())
        # After 30 days the trash is emptied for good.
        self.client.post("/documents/trash/", {"doc_ids": [self.charter.pk]})
        Document.with_trash.filter(pk=self.charter.pk).update(deleted_at=timezone.now() - timedelta(days=31))
        self.assertEqual(trash.purge_expired(), 1)
        self.assertFalse(Document.with_trash.filter(pk=self.charter.pk).exists())
        self.client.post("/documents/trash/", {"doc_ids": [self.spa.pk]})
        self.client.post("/documents/purge/", {"all": "1"})
        self.assertFalse(trash.trashed().exists())

    def test_viewer_cannot_change_or_delete(self):
        reader = User.objects.create_user("r", "r@example.com", "a-long-test-password")
        assign_role(reader, "viewer")
        verified_client(self.client, reader)
        self.assertEqual(self.client.post("/documents/trash/", {"doc_ids": [self.spa.pk]}).status_code, 403)
        self.assertEqual(self.client.post("/documents/change/", {"doc_ids": [self.spa.pk], "category": "legal"}).status_code, 403)
        page = self.client.get("/documents/", {"doc": self.spa.pk})
        self.assertNotContains(page, "Correct company, tag")
        self.assertNotContains(page, 'draggable="true"')
