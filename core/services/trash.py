"""The trash, as in Paperbrain: a deleted document leaves every list, search and Claude job at once, can be
restored for 30 days, then goes for good (file included)."""

from datetime import timedelta

from django.utils import timezone

from core.models import Document

DAYS = 30


def trash(docs):
    """Move documents to the trash (one by one, so that the change history records each). Returns how many."""
    n = 0
    for doc in docs:
        doc.deleted_at = timezone.now()
        doc.save(update_fields=["deleted_at"])
        n += 1
    return n


def trashed():
    return Document.with_trash.filter(deleted_at__isnull=False)


def restore(docs):
    """Back from the trash. A copy of the same file filed meanwhile for the same company wins: the trashed one
    is then deleted for good. Returns (restored, dropped)."""
    restored = dropped = 0
    for doc in docs:
        if Document.objects.filter(sha256=doc.sha256, company=doc.company_id).exclude(pk=doc.pk).exists():
            purge(doc)
            dropped += 1
            continue
        doc.deleted_at = None
        doc.save(update_fields=["deleted_at"])
        restored += 1
    return restored, dropped


def purge(doc):
    """Delete for good: the record, the file, its PDF copy and thumbnail."""
    from django.core.files.storage import default_storage

    for f in (doc.file, doc.preview):
        if f:
            f.delete(save=False)
    for suffix in (".jpg", ".none", "-zip.jpg", "-zip.none", "-audio.jpg", "-audio.none", "-video.jpg", "-video.none"):
        path = f"thumbs/{doc.pk}-{(doc.sha256 or '')[:12]}{suffix}"
        if default_storage.exists(path):
            default_storage.delete(path)
    doc.delete()


def purge_twins(sha256, company):
    """A file uploaded again while a copy of it is in the trash for the same company: the trashed copy goes, so
    that the new one can be saved (the database keeps one copy of a file per company)."""
    for doc in trashed().filter(sha256=sha256, company=company):
        purge(doc)


def purge_expired(days=DAYS):
    n = 0
    for doc in trashed().filter(deleted_at__lt=timezone.now() - timedelta(days=days)):
        purge(doc)
        n += 1
    return n
