"""Database-level ON DELETE for the suggested company of a document (see 0037)."""

from django.db import migrations


def apply_constraints(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0037_filing_to_verify")]

    operations = [migrations.RunPython(apply_constraints, migrations.RunPython.noop)]
