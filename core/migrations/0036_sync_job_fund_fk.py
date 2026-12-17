"""Database-level ON DELETE for the Claude job -> fund foreign key (see 0034)."""

from django.db import migrations


def apply_constraints(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0035_fill_job_fund")]

    operations = [migrations.RunPython(apply_constraints, migrations.RunPython.noop)]
