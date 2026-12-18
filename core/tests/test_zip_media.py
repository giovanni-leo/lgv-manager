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
