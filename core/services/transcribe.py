"""Transcripts of audio and video, made on the server with Whisper (faster-whisper): nothing leaves the server.

A recording is queued when it arrives (up to TRANSCRIBE_AUTO_MINUTES long) or when someone presses Transcribe;
the "transcriber" service (manage.py run_transcriber) takes them one at a time, apart from the worker, so that a
long recording never delays Claude's jobs. The transcript is stored on the document: its segments with their times
(for the clickable transcript) and its plain text in extracted_text (for search and Claude's questions)."""

import logging
import time

from django.conf import settings
from django.utils import timezone

from core.models import Document

from . import media

log = logging.getLogger(__name__)
_model = None


def enabled():
    return settings.TRANSCRIBE_ENABLED


def can_transcribe(doc):
    return enabled() and media.kind(doc.mime_type, doc.original_filename) is not None


def queue(doc):
    if can_transcribe(doc) and doc.transcript_status not in ("queued", "running"):
        doc.transcript_status = "queued"
        doc.save(update_fields=["transcript_status"])
    return doc


def maybe_queue(doc):
    """A new recording: transcribed straight away if it is not too long (longer ones on request)."""
    if not can_transcribe(doc) or not media.available():
        return doc
    duration = media.probe(doc.file.path)["duration"]
    if duration and duration <= settings.TRANSCRIBE_AUTO_MINUTES * 60:
        queue(doc)
    return doc


def _load():
    global _model
    if _model is None:
        from faster_whisper import WhisperModel

        _model = WhisperModel(settings.WHISPER_MODEL, device="cpu", compute_type="int8",
                              cpu_threads=settings.WHISPER_THREADS, download_root=settings.WHISPER_MODELS_DIR)
    return _model


def _decode(path):
    """The sound as Whisper wants it (16 kHz mono floats), decoded by ffmpeg: no dependence on the PyAV version that
    faster-whisper would otherwise use (newer ones changed its interface)."""
    import subprocess

    import numpy as np

    out = subprocess.run(["ffmpeg", "-v", "quiet", "-nostdin", "-i", path, "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True, timeout=3 * 3600).stdout
    return np.frombuffer(out, dtype=np.float32)


def stamp(seconds):
    seconds = int(seconds or 0)
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def plain_text(transcript):
    return " ".join(seg[2] for seg in (transcript or {}).get("segments", []))


def as_text_file(doc):
    """The transcript with its times, one line per segment, for download."""
    lines = [doc.title, ""]
    lines += [f"[{stamp(start)}] {text}" for start, _end, text in (doc.transcript or {}).get("segments", [])]
    if doc.summary:
        lines += ["", "Summary", "", doc.summary]
    return "\n".join(lines) + "\n"


def run(doc):
    """Transcribe one document; progress is saved as it goes, so the page can show it."""
    Document.with_trash.filter(pk=doc.pk).update(transcript_status="running")
    try:
        segments, info = _load().transcribe(_decode(doc.file.path), vad_filter=True, beam_size=5,
                                            multilingual=True)   # calls that switch language (Italian, English…)
        duration = float(getattr(info, "duration", 0) or 0)
        found, last_save = [], time.monotonic()
        for seg in segments:
            text = (seg.text or "").strip()
            if text:
                found.append([round(seg.start, 1), round(seg.end, 1), text])
            if time.monotonic() - last_save > 20:          # progress, and the text so far
                last_save = time.monotonic()
                Document.with_trash.filter(pk=doc.pk).update(transcript={
                    "language": info.language, "duration": duration, "segments": found,
                    "progress": min(99, int(100 * (seg.end / duration))) if duration else None})
        transcript = {"language": info.language, "duration": duration, "segments": found,
                      "model": settings.WHISPER_MODEL, "made": timezone.now().date().isoformat()}
        text = plain_text(transcript)[:400_000] or None
        Document.with_trash.filter(pk=doc.pk).update(transcript=transcript, transcript_status="done",
                                                     extracted_text=text)
        log.info("Transcribed document %s (%s, %s segments)", doc.pk, info.language, len(found))
        _suggest_again(doc.pk)
    except Exception as exc:  # noqa: BLE001 - a broken file fails alone; the service carries on
        log.exception("Could not transcribe document %s", doc.pk)
        Document.with_trash.filter(pk=doc.pk).update(transcript_status="failed",
                                                     transcript={"error": f"{type(exc).__name__}: {exc}"[:500]})


def _suggest_again(pk):
    """A recording still waiting in To verify: now that its words are known, its company and tag are suggested
    again from them (the first suggestion only had the file name)."""
    from . import filing

    doc = Document.objects.filter(pk=pk, review_status=Document.Review.PENDING).first()
    if doc is not None and doc.extracted_text:
        filing.receive(doc, hints=["A recording of a meeting or call: the text is its automatic transcript."])


def next_queued():
    return Document.with_trash.filter(transcript_status="queued", deleted_at__isnull=True).order_by("uploaded_at").first()


def requeue_interrupted():
    """Recordings left "running" by a service that stopped (restart, update) start again."""
    return Document.with_trash.filter(transcript_status="running").update(transcript_status="queued")
