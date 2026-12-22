# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from collections.abc import Iterable

from django.db import models, router
from django.utils import timezone

CONTENT_FIELDS = ("question", "answer", "short_answer")


def _normalized(text: object) -> str:
    """Text as the reader sees it: runs of whitespace (CRLF included) collapse, None reads as empty."""
    return " ".join(str(text or "").split())


class ContentDatedModel(models.Model):
    """Adds ``content_updated_at``: when the visible text last changed.

    ``modified_at`` moves on every save (reorder, activation, an import that writes the same text again), so it
    cannot tell a reader when the answer was last revised. ``save()`` compares the ``CONTENT_FIELDS`` it is about to
    write with the stored row and moves ``content_updated_at`` only when one differs in more than whitespace.
    A change of HTML markup counts. An unchanged text keeps the stored date, whatever the instance carries.

    ``QuerySet.update``, ``bulk_update`` and ``loaddata`` bypass ``save()``: they leave the date as it is (or as the
    fixture gives it), also when they write text.
    """

    content_updated_at = models.DateTimeField(
        default=timezone.now,
        editable=False,
        help_text="When question, answer or short answer last changed. Set on save, not on every write.",
    )

    class Meta:
        abstract = True

    def save(
        self,
        force_insert: bool | tuple = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        using = using or router.db_for_write(type(self), instance=self)
        update_fields = None if update_fields is None else set(update_fields)
        stored = self._stored_content(using)
        if stored and self._content_changed(stored, update_fields):
            self.content_updated_at = timezone.now()
            if update_fields is not None:
                update_fields.add("content_updated_at")
        elif stored:
            self.content_updated_at = stored["content_updated_at"]
        super().save(force_insert=force_insert, force_update=force_update, using=using, update_fields=update_fields)

    def _stored_content(self, using: str) -> dict | None:
        """The stored text and date, None for a row that does not exist yet."""
        if self.pk is None:
            return None
        rows = type(self)._base_manager.using(using).filter(pk=self.pk)
        return rows.values(*CONTENT_FIELDS, "content_updated_at").first()

    def _content_changed(self, stored: dict, update_fields: set[str] | None) -> bool:
        # __dict__ instead of getattr: a deferred field is not written and must not trigger a query here.
        written = [
            name
            for name in CONTENT_FIELDS
            if name in self.__dict__ and (update_fields is None or name in update_fields)
        ]
        return any(_normalized(self.__dict__[name]) != _normalized(stored[name]) for name in written)
