# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from django.db import models
from django.utils import timezone

CONTENT_FIELDS = ("question", "answer", "short_answer")


class ContentDatedModel(models.Model):
    """Adds ``content_updated_at``: when the visible text last changed.

    ``modified_at`` moves on every save (reorder, activation, an import that writes the same text again), so it
    cannot tell a reader when the answer was last revised. ``content_updated_at`` moves only when one of
    ``CONTENT_FIELDS`` differs from the value loaded from the database. Saves through ``QuerySet.update`` and
    ``bulk_update`` bypass ``save()`` and leave it unchanged.
    """

    content_updated_at = models.DateTimeField(
        default=timezone.now,
        help_text="When question, answer or short answer last changed. Set on save, not on every write.",
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self.pk is not None and self._content_changed():
            self.content_updated_at = timezone.now()
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = {*update_fields, "content_updated_at"}
        super().save(*args, **kwargs)
        self._content_snapshot = self._loaded_content()

    @classmethod
    def from_db(cls, db, field_names, values):
        instance = super().from_db(db, field_names, values)
        instance._content_snapshot = instance._loaded_content()
        return instance

    def _loaded_content(self) -> dict:
        # __dict__ instead of getattr: a deferred field must not trigger a query here.
        return {name: self.__dict__[name] for name in CONTENT_FIELDS if name in self.__dict__}

    def _content_changed(self) -> bool:
        snapshot = getattr(self, "_content_snapshot", None)
        if snapshot is None:
            return False
        current = self._loaded_content()
        return any(current.get(name) != value for name, value in snapshot.items())
