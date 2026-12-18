"""Zip archives and audio/video files on the Documents page, as in Paperbrain."""

import io
import shutil
import subprocess
import tempfile
import zipfile
from unittest import skipUnless

from django.contrib.auth.models import User
from django.test import TestCase

from core.models import Company, Document

from .test_auth import verified_client
from .test_documents import make_document, tiny_docx, tiny_pdf


def make_zip(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return buffer.getvalue()


class ZipTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.admin)
        self.company = Company.objects.create(name="NeuroPath SA")
        data = make_zip({"Series B/SPA_signed.pdf": tiny_pdf("Liquidation preference one times non participating"),
                         "Series B/Disclosure schedule.docx": tiny_docx("Capitalization table of NeuroPath"),
                         "Series B/photo.jpg": b"\xff\xd8\xff not really", "__MACOSX/._SPA_signed.pdf": b"x",
                         "notes.bin": b"\x00\x01"})
        self.zip = make_document(self.company, "Series B closing.zip", data, title="Series B closing set",
                                 category="subscription")

    def test_listing_search_and_preview(self):
        self.assertIn("SPA signed", self.zip.extracted_text)                       # the names, split into words
        titles = lambda q: [d.title for d in self.client.get("/documents/", {"q": q}).context["page"]]  # noqa: E731
        self.assertEqual(titles("liquidation preference"), ["Series B closing set"])  # the text of a PDF inside
        self.assertEqual(titles("capitalization"), ["Series B closing set"])          # and of a Word file
        self.assertEqual(titles("disclosure"), ["Series B closing set"])
        page = self.client.get(f"/documents/{self.zip.pk}/view/")
        self.assertContains(page, "4 files in the zip")                              # __MACOSX left out
        self.assertContains(page, "SPA_signed.pdf")
        self.assertContains(page, 'data-show="pdf"')
        self.assertContains(page, 'download="notes.bin"')
        self.assertContains(self.client.get("/documents/"), "🗜️")

    def test_one_file_from_inside(self):
        from core.services import zipview

        listing = zipview.entries(self.zip.file.path)
        spa = next(f for f in listing["files"] if f["base"] == "SPA_signed.pdf")
        r = self.client.get(f"/documents/{self.zip.pk}/zip/{spa['index']}/")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "application/pdf"))
        self.assertTrue(r["Content-Disposition"].startswith("inline"))
        self.assertTrue(b"".join(r.streaming_content).startswith(b"%PDF"))
        other = next(f for f in listing["files"] if f["base"] == "notes.bin")
        r = self.client.get(f"/documents/{self.zip.pk}/zip/{other['index']}/")
        self.assertTrue(r["Content-Disposition"].startswith("attachment"))
        self.assertEqual(self.client.get(f"/documents/{self.zip.pk}/zip/999/").status_code, 422)

    def test_thumbnail_card(self):
        r = self.client.get(f"/documents/{self.zip.pk}/thumb/")
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "image/jpeg"))

    def test_protected_file_and_damaged_zip(self):
        from core.services import zipview

        data = bytearray(make_zip({"secret.pdf": b"%PDF"}))
        data[6] |= 0x1                                       # mark the entry as encrypted (local header) ...
        at = data.find(b"PK\x01\x02")
        data[at + 8] |= 0x1                                  # ... and in the central directory
        locked = make_document(self.company, "locked.zip", bytes(data), title="Locked")
        self.assertTrue(zipview.entries(locked.file.path)["files"][0]["encrypted"])
        self.assertEqual(self.client.get(f"/documents/{locked.pk}/zip/0/").status_code, 422)
        self.assertContains(self.client.get(f"/documents/{locked.pk}/view/"), "🔒")
        broken = make_document(self.company, "broken.zip", b"PK not a zip", title="Broken")
        self.assertContains(self.client.get(f"/documents/{broken.pk}/view/"), "damaged")

    def test_office_files_are_not_zips(self):
        doc = make_document(self.company, "memo.docx", tiny_docx("Memo"), title="Memo")
        from core.services import office

        self.assertEqual(office.kind(doc), "office")


def ffmpeg_clip(seconds=1, video=True):
    with tempfile.TemporaryDirectory() as work:
        target = f"{work}/clip.{'mp4' if video else 'mp3'}"
        source = (["-f", "lavfi", "-i", f"testsrc=duration={seconds}:size=160x120:rate=10"] if video else []) + \
            ["-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}"]
        subprocess.run(["ffmpeg", "-v", "quiet", "-y", *source, "-metadata", "creation_time=2026-05-04T10:00:00Z",
                        "-shortest", target], check=True, timeout=60)
        with open(target, "rb") as fh:
            return fh.read()


@skipUnless(shutil.which("ffmpeg"), "ffmpeg is not installed")
class MediaTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.admin)
        self.company = Company.objects.create(name="NeuroPath SA")

    def test_video_streams_in_pieces(self):
        data = ffmpeg_clip()
        doc = make_document(self.company, "pitch.mp4", data, title="Pitch video")
        page = self.client.get(f"/documents/{doc.pk}/view/")
        self.assertContains(page, f'<video class="media-video" src="/documents/{doc.pk}/media/"')
        r = self.client.get(f"/documents/{doc.pk}/media/", HTTP_RANGE="bytes=10-29")
        self.assertEqual((r.status_code, r["Content-Range"], r["Content-Length"]),
                         (206, f"bytes 10-29/{len(data)}", "20"))
        self.assertEqual(b"".join(r.streaming_content), data[10:30])
        r = self.client.get(f"/documents/{doc.pk}/media/")
        self.assertEqual((r.status_code, r["Accept-Ranges"]), (200, "bytes"))
        self.assertEqual(self.client.get(f"/documents/{doc.pk}/media/", HTTP_RANGE=f"bytes={len(data) + 5}-").status_code,
                         416)
        self.assertEqual(self.client.get(f"/documents/{doc.pk}/thumb/").status_code, 200)   # a frame

    def test_audio_card_and_recording_date(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        data = ffmpeg_clip(video=False)
        r = self.client.post("/documents/upload/", {"file": SimpleUploadedFile("call.mp3", data, content_type="audio/mpeg"),
                                                    "company": self.company.pk, "category": "other", "relpath": "call.mp3"})
        doc = Document.objects.get(pk=r.json()["id"])
        self.assertEqual(str(doc.document_date), "2026-05-04")
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"), "<audio")
        self.assertEqual(self.client.get(f"/documents/{doc.pk}/thumb/").status_code, 200)
        self.assertContains(self.client.get("/documents/"), "🎵")
        self.assertEqual(self.client.get(f"/documents/{make_document(self.company, 'a.pdf', tiny_pdf('x')).pk}/media/").status_code, 404)


class FakeWhisper:
    """Stands in for faster-whisper's model: the speech below, whatever the file."""

    def transcribe(self, path, **kwargs):
        from types import SimpleNamespace as NS

        spoken = [(0.0, 4.2, "Welcome to the NeuroPath board call."), (4.2, 9.8, "Revenue grew to 1.2 million."),
                  (9.8, 15.0, "We plan a down round in March.")]
        return iter(NS(start=a, end=b, text=" " + t) for a, b, t in spoken), NS(language="en", duration=15.0)


class WithFakeWhisper(TestCase):
    def setUp(self):
        from unittest import mock

        from core.services import transcribe

        self.admin = User.objects.create_superuser("g", "g@example.com", "a-long-test-password")
        verified_client(self.client, self.admin)
        self.company = Company.objects.create(name="NeuroPath SA")
        patcher = mock.patch.object(transcribe, "_load", return_value=FakeWhisper())
        patcher.start()
        self.addCleanup(patcher.stop)


@skipUnless(shutil.which("ffmpeg"), "ffmpeg is not installed")
class TranscriptTests(WithFakeWhisper):
    def upload(self, name="call.mp3"):
        from django.core.files.uploadedfile import SimpleUploadedFile

        r = self.client.post("/documents/upload/", {"file": SimpleUploadedFile(name, ffmpeg_clip(video=False), "audio/mpeg"),
                                                    "company": self.company.pk, "category": "board_minutes",
                                                    "relpath": name})
        return Document.objects.get(pk=r.json()["id"])

    def test_short_recording_is_transcribed_and_searchable(self):
        from django.core.management import call_command

        doc = self.upload()
        self.assertEqual(doc.transcript_status, "queued")                       # short: straight away
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"), "Waiting for the transcriber")
        call_command("run_transcriber", "--once")
        doc.refresh_from_db()
        self.assertEqual(doc.transcript_status, "done")
        self.assertEqual(doc.transcript["segments"][1], [4.2, 9.8, "Revenue grew to 1.2 million."])
        self.assertIn("down round", doc.extracted_text)
        page = self.client.get("/documents/", {"q": "down round"})
        self.assertEqual([d.title for d in page.context["page"]], [doc.title])  # found by what was said
        view = self.client.get(f"/documents/{doc.pk}/view/")
        self.assertContains(view, 'data-start="4.2"')
        self.assertContains(view, "00:04")
        txt = self.client.get(f"/documents/{doc.pk}/transcript.txt")
        self.assertIn("[00:09] We plan a down round in March.", txt.content.decode())

    def test_long_recording_on_request_and_failure(self):
        from unittest import mock

        from django.core.management import call_command
        from django.test import override_settings

        from core.services import transcribe

        with override_settings(TRANSCRIBE_AUTO_MINUTES=0):
            doc = self.upload()
        self.assertIsNone(doc.transcript_status)                                 # too long: on request
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"), "🎙 Transcribe")
        self.client.post(f"/documents/{doc.pk}/transcribe/")
        doc.refresh_from_db()
        self.assertEqual(doc.transcript_status, "queued")
        with mock.patch.object(transcribe, "_load", side_effect=RuntimeError("no model")):
            call_command("run_transcriber", "--once")
        doc.refresh_from_db()
        self.assertEqual((doc.transcript_status, doc.transcript["error"]), ("failed", "RuntimeError: no model"))
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"), "Try again")

    def test_summary_by_claude(self):
        from unittest import mock

        from django.core.management import call_command
        from django.test import override_settings

        from core.ai import claude, jobs
        from core.ai.schemas import RecordingSummary

        doc = self.upload()
        call_command("run_transcriber", "--once")
        with override_settings(AI_ENABLED=True):
            self.client.post(f"/documents/{doc.pk}/summarize/")
        answer = RecordingSummary(summary="Board call of NeuroPath.", key_points=["Revenue up"],
                                  figures=["Revenue: 1.2 million"], decisions=[], next_steps=["Prepare the March round"])
        with mock.patch.object(claude, "summarize_recording", return_value=(answer, claude.Usage(3000, 300))) as m:
            jobs.run_job(jobs.claim_next_job())
        self.assertIn("down round", m.call_args.args[1])
        doc.refresh_from_db()
        self.assertIn("Next steps\n- Prepare the March round", doc.summary)
        self.assertNotIn("Decisions", doc.summary)
        self.assertContains(self.client.get(f"/documents/{doc.pk}/view/"), "Board call of NeuroPath.")
        from core.models import Interaction

        note = Interaction.objects.get(document=doc)                              # the note of the call, written
        self.assertEqual((note.company, note.summary, note.kind), (self.company, doc.title, "note"))
        self.assertIn("Prepare the March round", note.details)


def browser_recording(seconds=3):
    """Like what MediaRecorder sends: opus in webm, without the length written in the file."""
    with tempfile.TemporaryDirectory() as work:
        target = f"{work}/rec.webm"
        subprocess.run(["ffmpeg", "-v", "quiet", "-y", "-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}",
                        "-c:a", "libopus", "-live", "1", "-f", "webm", target], check=True, timeout=60)
        with open(target, "rb") as fh:
            return fh.read()


@skipUnless(shutil.which("ffmpeg"), "ffmpeg is not installed")
class RecordingTests(WithFakeWhisper):
    def post(self, **fields):
        from django.core.files.uploadedfile import SimpleUploadedFile

        name = "Meeting 2026-12-18 14-30.webm"
        r = self.client.post("/documents/upload/", {"file": SimpleUploadedFile(name, browser_recording(), "audio/webm"),
                                                    "relpath": name, "recorded": "1", **fields})
        return Document.objects.get(pk=r.json()["id"])

    def test_recorded_on_a_company_page(self):
        from core.services import media, office

        doc = self.post(company=self.company.pk, category="meeting")
        self.assertEqual((doc.company, doc.category, doc.review_status, doc.title),
                         (self.company, "meeting", None, "Meeting 2026-12-18 14-30"))
        self.assertEqual((office.kind(doc), doc.transcript_status), ("audio", "queued"))  # audio, always transcribed
        self.assertAlmostEqual(media.probe(doc.file.path)["duration"], 3, delta=0.5)  # its length now written
        page = self.client.get(f"/companies/{self.company.pk}/")
        self.assertContains(page, "data-recorder")
        self.assertContains(page, "It will be filed for NeuroPath SA")

    def test_recorded_without_company_is_suggested_again_from_the_transcript(self):
        from django.core.management import call_command

        doc = self.post()
        self.assertEqual((doc.review_status, doc.suggested_company), ("pending", None))
        call_command("run_transcriber", "--once")
        doc.refresh_from_db()
        # The transcript names "NeuroPath": the company is suggested from it (without Claude: from the names).
        self.assertEqual((doc.suggested_company, doc.company_confidence), (self.company, 0.6))
        self.assertContains(self.client.get("/documents/"), 'id="recorder-dialog"')
