"""Search as in Paperbrain: accents ignored and words reduced to their stem. The search column is rebuilt
with a text search configuration "vc_search" (english, with unaccent) and now includes the file name."""

import django.contrib.postgres.indexes
import django.contrib.postgres.search
import django.db.models.expressions
import django.db.models.functions.comparison
import django.db.models.functions.text
from django.db import migrations, models

CREATE_CONFIG = """
CREATE EXTENSION IF NOT EXISTS unaccent;
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_ts_config WHERE cfgname = 'vc_search') THEN
    CREATE TEXT SEARCH CONFIGURATION vc_search (COPY = english);
    ALTER TEXT SEARCH CONFIGURATION vc_search
      ALTER MAPPING FOR hword, hword_part, word WITH unaccent, english_stem;
  END IF;
END $$;
"""


def _text(value):
    return models.Value(value, output_field=models.TextField())


class Migration(migrations.Migration):
    dependencies = [("core", "0032_remove_champion")]

    operations = [
        migrations.RunSQL(CREATE_CONFIG, migrations.RunSQL.noop),
        migrations.RemoveIndex(model_name="document", name="documents_search_idx"),
        migrations.RemoveField(model_name="document", name="search"),
        migrations.AddField(
            model_name="document",
            name="search",
            field=models.GeneratedField(
                db_persist=True,
                expression=django.contrib.postgres.search.SearchVector(
                    models.Func(
                        django.db.models.functions.text.Concat(
                            django.db.models.functions.comparison.Coalesce("title", _text("")), _text(" "),
                            django.db.models.functions.comparison.Coalesce("original_filename", _text("")),
                            _text(" "),
                            django.db.models.functions.comparison.Coalesce("extracted_text", _text("")),
                            output_field=models.TextField()),
                        models.Value("[[:punct:]]"), models.Value(" "), models.Value("g"),
                        function="regexp_replace", output_field=models.TextField()),
                    config="vc_search"),
                output_field=django.contrib.postgres.search.SearchVectorField(),
            ),
        ),
        migrations.AddIndex(model_name="document",
                            index=django.contrib.postgres.indexes.GinIndex(fields=["search"], name="documents_search_idx")),
    ]
