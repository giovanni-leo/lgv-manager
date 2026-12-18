"""News found by Claude kept their source as a "Source: https://…" line in the text: it becomes the link."""

import re

from django.db import migrations

SOURCE = re.compile(r"^Source: (https?://\S+)\s*$", re.M)


def move_links(apps, schema_editor):
    Interaction = apps.get_model("core", "Interaction")
    for item in Interaction.objects.filter(details__contains="Source: http"):
        found = SOURCE.search(item.details or "")
        if not found:
            continue
        item.url = found.group(1)[:1000]
        item.details = SOURCE.sub("", item.details).strip() or None
        item.save(update_fields=["url", "details"])


class Migration(migrations.Migration):
    dependencies = [("core", "0043_notes_agenda_news")]

    operations = [migrations.RunPython(move_links, migrations.RunPython.noop)]
