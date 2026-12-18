"""The transcriber: turns recordings into text, one at a time (a service of its own, see docker-compose.yml)."""

import logging
import signal
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections, connection

log = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Transcribe audio and video documents waiting for it (Whisper, on this server)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Transcribe what is waiting, then stop.")

    def handle(self, once=False, **options):
        from core.services import transcribe

        self.running = True
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "running", False))
        if not transcribe.enabled():
            log.info("Transcription is off (TRANSCRIBE_ENABLED=0).")
            while self.running and not once:
                time.sleep(60)
            return
        transcribe.requeue_interrupted()
        log.info("Transcriber started")
        while self.running:
            if not connection.in_atomic_block:      # drop broken or expired connections between recordings
                close_old_connections()
            doc = transcribe.next_queued()
            if doc:
                log.info("Transcribing document %s", doc.pk)
                transcribe.run(doc)
                continue
            if once:
                break
            time.sleep(10)
