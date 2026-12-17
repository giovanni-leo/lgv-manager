"""Give existing Claude jobs the fund of their company, round or email (or the only fund there is)."""

from django.db import migrations

SQL = """
UPDATE ai_jobs j SET fund_id = c.fund_id FROM companies c WHERE j.fund_id IS NULL AND j.company_id = c.id;
UPDATE ai_jobs j SET fund_id = d.fund_id FROM deals d WHERE j.fund_id IS NULL AND j.deal_id = d.id;
UPDATE ai_jobs j SET fund_id = e.fund_id FROM inbound_emails e WHERE j.fund_id IS NULL AND j.inbound_email_id = e.id;
UPDATE ai_jobs SET fund_id = (SELECT min(id) FROM investing_entities)
 WHERE fund_id IS NULL AND (SELECT count(*) FROM investing_entities) = 1;
"""


def fill(apps, schema_editor):
    from core import db_constraints

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(SQL)
        db_constraints.apply_sql(cursor)


class Migration(migrations.Migration):
    dependencies = [("core", "0034_job_fund_and_history")]

    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
