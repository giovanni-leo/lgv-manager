"""Small pictures of documents for the list, as in Paperbrain: the first page of a PDF (or of the PDF copy of a
Word, Excel or PowerPoint file, once made), or the image itself made small. Made the first time they are asked
for and kept; a document without one shows an icon."""

import os
import subprocess
import tempfile
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage

from . import office

SIZE = 320
MAX_PIXELS = 100_000_000          # bigger images get no thumbnail (memory)


def _key(doc, suffix):
    return f"thumbs/{doc.pk}-{doc.sha256[:12]}{suffix}"


def _pdf_page(path):
    with tempfile.TemporaryDirectory() as work:
        prefix = os.path.join(work, "t")
        subprocess.run(["pdftoppm", "-jpeg", "-singlefile", "-f", "1", "-l", "1", "-scale-to", str(SIZE), path, prefix],
                       capture_output=True, timeout=30, check=True)
        with open(prefix + ".jpg", "rb") as fh:
            return fh.read()


def _from_file(field, suffix=".pdf"):
    with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
        with field.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                tmp.write(chunk)
        tmp.flush()
        return _pdf_page(tmp.name)


def _image(field):
    from PIL import Image

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    with field.open("rb") as fh, Image.open(fh) as image:
        if image.width * image.height > MAX_PIXELS:
            return None
        image.draft("RGB", (SIZE, SIZE))
        small = image.convert("RGB")
        small.thumbnail((SIZE, SIZE))
        out = BytesIO()
        small.save(out, "JPEG", quality=80)
        return out.getvalue()


def thumbnail(doc):
    """The storage path of the document's thumbnail, made if needed; None if it has none."""
    import shutil

    if not shutil.which("pdftoppm"):
        return None                            # poppler not installed: icons only, try again later
    path, none = _key(doc, ".jpg"), _key(doc, ".none")
    if default_storage.exists(path):
        return path
    if default_storage.exists(none):
        return None
    how = office.kind(doc)
    data = None
    try:
        if how == "pdf":
            data = _from_file(doc.file)
        elif how == "office":
            if not doc.preview:
                return None                    # not yet: the PDF copy is made when the document is first opened
            data = _from_file(doc.preview)
        elif how == "image":
            data = _image(doc.file)
    except Exception:  # noqa: BLE001 - a damaged or hostile file simply gets no thumbnail
        data = None
    if not data:
        default_storage.save(none, ContentFile(b""))
        return None
    return default_storage.save(path, ContentFile(data))
