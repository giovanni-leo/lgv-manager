"""Database-level ON DELETE for the deal -> portfolio company foreign key (see 0005)."""

from django.db import migrations


def apply_constraints(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0025_deal_portfolio_company")]

    operations = [migrations.RunPython(apply_constraints, migrations.RunPython.noop)]
