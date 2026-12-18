"""Audio and video, as in Paperbrain: what kind of file, its length and recording date (ffprobe), and a thumbnail:
a frame from the start of a video, the cover picture of an audio file, or a drawn card with its length.

The browser plays the file itself, streamed in pieces (see views_documents.document_media). ffmpeg and ffprobe run
with a time limit: a broken file only loses its thumbnail."""

import io
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime

AUDIO_EXTENSIONS = {"mp3", "m4a", "aac", "wav", "ogg", "oga", "opus", "flac", "wma", "aiff", "aif", "amr"}
VIDEO_EXTENSIONS = {"mp4", "m4v", "mov", "webm", "mkv", "avi", "wmv", "3gp", "mpg", "mpeg", "mts", "m2ts"}


def kind(mime, filename):
    """"audio", "video" or None."""
    ext = os.path.splitext(filename or "")[1].lower().lstrip(".")
    if (mime or "").lower().startswith("audio/") and ext in {"webm", "mp4", "ogg"}:
        return "audio"                       # e.g. a meeting recorded in the browser: audio in a .webm
    if ext in VIDEO_EXTENSIONS:
        return "video"
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    mime = (mime or "").lower()
    if mime.startswith("video/"):
        return "video"
    if mime.startswith("audio/"):
        return "audio"
    return None


def available():
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def probe(path):
    """{"duration": seconds or None, "created": date or None, "has_picture": bool}."""
    try:
        out = subprocess.run(["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path],
                             capture_output=True, timeout=30, check=True).stdout
        info = json.loads(out or b"{}")
    except Exception:  # noqa: BLE001
        return {"duration": None, "created": None, "has_picture": False}
    fmt = info.get("format", {})
    try:
        duration = float(fmt.get("duration"))
    except (TypeError, ValueError):
        duration = None
    created = None
    tags = {k.lower(): v for k, v in (fmt.get("tags") or {}).items()}
    for key in ("creation_time", "com.apple.quicktime.creationdate", "date"):
        value = tags.get(key)
        if value and len(value) >= 10:
            try:
                created = datetime.fromisoformat(value[:10]).date()
                break
            except ValueError:
                continue
    has_picture = any(s.get("codec_type") == "video" for s in info.get("streams", []))
    return {"duration": duration, "created": created, "has_picture": has_picture}


def recording_date(path):
    if not available():
        return None
    created = probe(path)["created"]
    return created if created and created.year >= 1990 else None   # cameras without a clock write 1970 or 1904


def length_label(seconds):
    if not seconds:
        return ""
    seconds = int(round(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _frame(path, size, seek):
    with tempfile.TemporaryDirectory() as work:
        target = os.path.join(work, "frame.jpg")
        cmd = ["ffmpeg", "-v", "quiet", "-y"] + (["-ss", seek] if seek else []) + [
            "-i", path, "-an", "-frames:v", "1", "-vf", f"scale='min({size},iw)':-2", "-q:v", "4", target]
        try:
            subprocess.run(cmd, capture_output=True, timeout=60, check=True)
            with open(target, "rb") as fh:
                data = fh.read()
            return data or None
        except Exception:  # noqa: BLE001
            return None


def _audio_card(duration, size):
    from PIL import Image, ImageDraw

    from .zipview import font

    width, height = size, int(size * 0.75)
    image = Image.new("RGB", (width, height), (240, 247, 244))
    draw = ImageDraw.Draw(image)
    draw.ellipse((width / 2 - 52, height / 2 - 70, width / 2 + 52, height / 2 + 34), fill=(11, 110, 79))
    draw.text((width / 2, height / 2 - 18), "♪", font=font(64), fill=(255, 255, 255), anchor="mm")
    label = "Audio" + (f" · {length_label(duration)}" if duration else "")
    draw.text((width / 2, height / 2 + 62), label, font=font(20), fill=(40, 48, 56), anchor="mm")
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    return out.getvalue()


def thumbnail(path, media_kind, size=320):
    """JPEG bytes: a frame a second into a video (or its first one), an audio file's cover, or a card."""
    if not available():
        return None
    if media_kind == "video":
        return _frame(path, size, "1") or _frame(path, size, None)
    info = probe(path)
    return (info["has_picture"] and _frame(path, size, None)) or _audio_card(info["duration"], size)


def remux(data, suffix=".webm"):
    """Recordings made in the browser have no length written in them (players cannot jump, the length shows as
    unknown): rewriting the container with ffmpeg, without re-encoding, adds it. Returns the new bytes, or the
    same ones if it fails."""
    if not available():
        return data
    with tempfile.TemporaryDirectory() as work:
        source, target = os.path.join(work, "in" + suffix), os.path.join(work, "out" + suffix)
        with open(source, "wb") as fh:
            fh.write(data)
        try:
            subprocess.run(["ffmpeg", "-v", "quiet", "-nostdin", "-y", "-i", source, "-c", "copy", target],
                           capture_output=True, timeout=600, check=True)
            with open(target, "rb") as fh:
                fixed = fh.read()
            return fixed or data
        except Exception:  # noqa: BLE001
            return data
