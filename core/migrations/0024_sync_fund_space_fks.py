"""Database-level ON DELETE for the fund of each record (see 0005)."""

from django.db import migrations


def apply_constraints(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0023_fund_spaces")]

    operations = [migrations.RunPython(apply_constraints, migrations.RunPython.noop)]
