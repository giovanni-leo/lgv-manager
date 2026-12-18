"""Zip archives uploaded before their contents were read: the names (and text) of the files inside become
searchable. Data only; files that cannot be read are left as they are."""

from django.db import migrations


def read_zips(apps, schema_editor):
    from django.core.files.storage import default_storage

    from core.services.doc_text import extract_text

    Document = apps.get_model("core", "Document")
    for doc in Document.objects.filter(original_filename__iendswith=".zip").only("pk", "file", "original_filename"):
        try:
            with default_storage.open(doc.file.name, "rb") as fh:
                text = extract_text(fh.read(), doc.original_filename, "application/zip")
        except Exception:  # noqa: BLE001 - a missing or damaged file stays as it is
            continue
        if text:
            Document.objects.filter(pk=doc.pk).update(extracted_text=text)


class Migration(migrations.Migration):
    dependencies = [("core", "0039_document_trash")]

    operations = [migrations.RunPython(read_zips, migrations.RunPython.noop)]
