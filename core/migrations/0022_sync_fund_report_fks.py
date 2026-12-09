"""Database-level ON DELETE for the investor report foreign keys (see 0005)."""

from django.db import migrations


def apply_constraints(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0021_fund_reports")]

    operations = [migrations.RunPython(apply_constraints, migrations.RunPython.noop)]
