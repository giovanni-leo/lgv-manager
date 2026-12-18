"""Zip archives, as in Paperbrain: the list of files inside (shown in the preview, drawn as the thumbnail,
searchable) and one file at a time on request.

Only the archive's index is read for the list; a single file is extracted when asked for, and only up to
MAX_ENTRY_BYTES (the size the index declares, which zipfile also enforces while reading), so a malformed archive
or a "zip bomb" cannot fill the memory or the disk. Word/Excel files are zip archives too: only real .zip files
count here."""

import io
import os
import re
import zipfile
from datetime import datetime
from pathlib import PurePath

ZIP_MIMES = {"application/zip", "application/x-zip-compressed", "application/x-zip", "multipart/x-zip"}
MAX_LISTED = 2000
MAX_ENTRY_BYTES = 100 * 1024 * 1024
MAX_READ_FOR_TEXT = 20 * 1024 * 1024        # files inside read for the search, each
MAX_FILES_FOR_TEXT = 200
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf"]
SHOWN = re.compile(r"\.(pdf|jpe?g|png|gif|webp)$", re.I)       # opened in the preview; the rest is downloaded


class EntryUnavailable(Exception):
    pass


def is_zip(mime, filename):
    return (mime or "").lower() in ZIP_MIMES or (filename or "").lower().endswith(".zip")


def _name(info):
    """The entry's name as written: zips made without the UTF-8 flag (macOS, older Windows) store UTF-8 or the
    Western DOS code page, which zipfile reads as cp437."""
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode("cp437", errors="replace")
    for encoding in ("utf-8", "cp850"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return info.filename


def _hidden(name):
    """macOS and Windows leave these in zips: not the user's files."""
    return name.startswith("__MACOSX/") or os.path.basename(name.rstrip("/")) in (".DS_Store", "Thumbs.db",
                                                                                 "desktop.ini")


def _open(source):
    return zipfile.ZipFile(io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source)


def entries(source):
    """{"files": [{index, name, base, folder, size, date, encrypted, shown}], "total": n}; ``source`` is a path,
    an open file or the bytes. Folders are left out (they show in the names); at most MAX_LISTED listed."""
    with _open(source) as archive:
        files, total = [], 0
        for index, info in enumerate(archive.infolist()):
            name = _name(info)
            if info.is_dir() or _hidden(name):
                continue
            total += 1
            if len(files) < MAX_LISTED:
                try:
                    when = datetime(*info.date_time).date()
                except ValueError:
                    when = None
                parts = name.split("/")
                files.append({"index": index, "name": name, "base": parts[-1], "folder": " › ".join(parts[:-1]),
                              "size": info.file_size, "date": when, "encrypted": bool(info.flag_bits & 0x1),
                              "shown": bool(SHOWN.search(parts[-1]))})
        return {"files": files, "total": total}


def searchable_text(data):
    """For the search and Claude: the names of the files inside (also split into words, so that
    "SPA_signed.pdf" is found by "signed"), then the text of the PDF, Word, Excel and text files inside."""
    from .doc_text import extract_text

    listing = entries(data)
    lines = []
    for f in listing["files"]:
        words = re.sub(r"[_\-./\\]+", " ", f["name"]).strip()
        lines.append(f"{f['name']} {words}")
    texts = []
    with _open(data) as archive:
        infos = archive.infolist()
        for f in listing["files"][:MAX_FILES_FOR_TEXT]:
            info = infos[f["index"]]
            if f["encrypted"] or info.file_size > MAX_READ_FOR_TEXT \
                    or PurePath(f["base"]).suffix.lower() not in {".pdf", ".docx", ".xlsx", ".xlsm", ".txt", ".md", ".csv"}:
                continue
            try:
                with archive.open(info) as fh:
                    text = extract_text(fh.read(MAX_READ_FOR_TEXT + 1), f["base"])
            except Exception:  # noqa: BLE001 - a damaged file inside only loses its text
                text = None
            if text:
                texts.append(f"[{f['name']}] {text}")
    return "\n".join(lines + texts)


def open_entry(path, index):
    """(name, size, readable file, archive to close) of one file inside."""
    archive = zipfile.ZipFile(path)
    try:
        infos = archive.infolist()
        if not 0 <= index < len(infos) or infos[index].is_dir():
            raise EntryUnavailable("File not found in the zip.")
        info = infos[index]
        if info.flag_bits & 0x1:
            raise EntryUnavailable("This file in the zip is protected by a password: download the zip and open it "
                                   "on your computer.")
        if info.file_size > MAX_ENTRY_BYTES:
            raise EntryUnavailable("This file is too large to open from here: download the zip.")
        return _name(info), info.file_size, archive.open(info), archive
    except Exception:
        archive.close()
        raise


def font(size):
    from PIL import ImageFont

    for candidate in FONT_PATHS:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _fit(draw, text, fnt, width):
    if draw.textlength(text, font=fnt) <= width:
        return text
    while text and draw.textlength(text + "…", font=fnt) > width:
        text = text[:-1]
    return text + "…"


def draw_thumbnail(path, size=320):
    """JPEG bytes: a card with a zip badge, how many files there are and the first names."""
    from PIL import Image, ImageDraw

    listing = entries(path)
    width, height = size, int(size * 0.75)
    image = Image.new("RGB", (width, height), (246, 250, 248))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((12, 12, 70, 46), radius=7, fill=(11, 110, 79))
    draw.text((41, 29), "ZIP", font=font(18), fill=(255, 255, 255), anchor="mm")
    total = listing["total"]
    draw.text((82, 29), f"{total} file{'s' if total != 1 else ''}", font=font(19), fill=(40, 48, 56), anchor="lm")
    names = font(17)
    y, line = 60, 23
    room = (height - y - 6) // line
    shown = listing["files"][: room if total <= room else room - 1]
    for entry in shown:
        draw.text((16, y), _fit(draw, entry["base"], names, width - 32), font=names, fill=(40, 48, 56))
        y += line
    if total > len(shown):
        draw.text((16, y), f"… and {total - len(shown)} more", font=names, fill=(110, 118, 128))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()
