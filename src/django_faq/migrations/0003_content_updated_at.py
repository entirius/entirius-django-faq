# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

import django.utils.timezone
from django.db import migrations, models
from django.db.models import F

HELP_TEXT = "When question, answer or short answer last changed. Set on save, not on every write."


def backfill_from_modified_at(apps, schema_editor):
    """Existing rows get their last write time: the best known date of their text. QuerySet.update skips auto_now."""
    for model_name in ("FaqItem", "FaqItemT9N"):
        apps.get_model("django_faq", model_name).objects.update(content_updated_at=F("modified_at"))


class Migration(migrations.Migration):
    dependencies = [
        ("django_faq", "0001_squashed_0002_faqitemt9n_url_key"),
    ]

    operations = [
        migrations.AddField(
            model_name="faqitem",
            name="content_updated_at",
            field=models.DateTimeField(default=django.utils.timezone.now, editable=False, help_text=HELP_TEXT),
        ),
        migrations.AddField(
            model_name="faqitemt9n",
            name="content_updated_at",
            field=models.DateTimeField(default=django.utils.timezone.now, editable=False, help_text=HELP_TEXT),
        ),
        migrations.RunPython(backfill_from_modified_at, migrations.RunPython.noop),
    ]
