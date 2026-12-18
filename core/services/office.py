"""Word, Excel and PowerPoint files cannot be shown by a browser: the server makes a PDF copy of each with
LibreOffice (as Paperbrain does). The copy is only for reading; the original stays as it is for download."""

import os
import shutil
import subprocess
import tempfile
from pathlib import PurePath

from django.core.files.base import ContentFile

CONVERT_TIMEOUT = 110          # below the web server's 120 s
OFFICE_EXTENSIONS = {".doc", ".docx", ".docm", ".dot", ".dotx", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx", ".pptm",
                     ".pps", ".ppsx", ".odt", ".ods", ".odp", ".rtf"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


class ConversionError(Exception):
    pass


def kind(document):
    """How the document is shown: pdf, office (through a PDF copy), image, zip (its list of files), audio, video,
    text or none."""
    suffix = PurePath(document.original_filename or document.file.name).suffix.lower()
    mime = (document.mime_type or "").lower()
    if mime == "application/pdf" or suffix == ".pdf":
        return "pdf"
    if suffix in OFFICE_EXTENSIONS:
        return "office"
    if mime.startswith("image/") or suffix in IMAGE_EXTENSIONS:
        return "image"
    from . import media, zipview

    if zipview.is_zip(mime, document.original_filename):
        return "zip"
    media_kind = media.kind(mime, document.original_filename)
    if media_kind:
        return media_kind
    if document.extracted_text:
        return "text"
    return "none"


def available():
    return shutil.which("soffice") is not None


def make_preview(document):
    """Create the PDF copy of an Office document (once). Returns the document."""
    if document.preview or kind(document) != "office":
        return document
    if not available():
        raise ConversionError("LibreOffice is not installed on the server.")
    suffix = PurePath(document.original_filename).suffix.lower() or ".bin"
    with tempfile.TemporaryDirectory() as work:
        source = os.path.join(work, f"source{suffix}")
        with document.file.open("rb") as fh, open(source, "wb") as out:
            shutil.copyfileobj(fh, out)
        profile = f"file://{os.path.join(work, 'profile')}"      # one profile per run: no lock between runs
        try:
            subprocess.run(["soffice", f"-env:UserInstallation={profile}", "--headless", "--norestore",
                            "--convert-to", "pdf", "--outdir", work, source],
                           capture_output=True, timeout=CONVERT_TIMEOUT, check=True, env={**os.environ, "HOME": work})
        except (subprocess.SubprocessError, OSError) as exc:
            raise ConversionError(f"LibreOffice could not convert {document.original_filename}.") from exc
        produced = os.path.join(work, "source.pdf")
        if not os.path.exists(produced):
            raise ConversionError(f"LibreOffice produced no PDF for {document.original_filename}.")
        with open(produced, "rb") as fh:
            document.preview.save(f"{PurePath(document.file.name).stem}.pdf", ContentFile(fh.read()), save=False)
    type(document).objects.filter(pk=document.pk).update(preview=document.preview.name)
    return document


def pending(limit=3):
    """Office documents still without a PDF copy (converted by the worker, a few at a time)."""
    from django.db.models import Q

    from core.models import Document

    office = Q()
    for ext in OFFICE_EXTENSIONS:
        office |= Q(original_filename__iendswith=ext)
    return list(Document.objects.filter(office, preview_failed=False).filter(Q(preview__isnull=True) | Q(preview=""))
                .order_by("-uploaded_at")[:limit])
