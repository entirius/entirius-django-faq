# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.

from datetime import UTC, datetime
from importlib import import_module

import pytest
from django.apps import apps
from django.utils.dateparse import parse_datetime

from django_faq.models import FaqItem, FaqItemT9N
from django_faq.services import item_service

OLD = datetime(2025, 1, 15, 12, 0, tzinfo=UTC)
OLDER = datetime(2024, 6, 1, 12, 0, tzinfo=UTC)


def _backdate(model, pk, when=OLD):
    """QuerySet.update skips save(), so the stored date is exactly ``when``."""
    model.objects.filter(pk=pk).update(content_updated_at=when)


@pytest.fixture
def item(faq_item):
    _backdate(FaqItem, faq_item.pk)
    return FaqItem.objects.get(pk=faq_item.pk)


@pytest.fixture
def t9n(item, language_pl):
    row = FaqItemT9N.objects.create(
        item=item, language=language_pl, question="Q PL", answer="A PL", short_answer="S PL"
    )
    _backdate(FaqItemT9N, row.pk)
    return FaqItemT9N.objects.get(pk=row.pk)


@pytest.mark.django_db
class TestModel:
    def test_new_item_gets_a_date(self, faq_item):
        assert faq_item.content_updated_at is not None

    def test_same_text_saved_again_keeps_date(self, item):
        item.answer = item.answer
        item.save()
        item.refresh_from_db()
        assert item.content_updated_at == OLD

    def test_non_content_change_keeps_date(self, item):
        item.position = 7
        item.is_active = False
        item.save()
        item.refresh_from_db()
        assert item.content_updated_at == OLD

    @pytest.mark.parametrize("field", ["question", "answer", "short_answer"])
    def test_content_change_moves_date(self, item, field):
        setattr(item, field, "Changed")
        item.save()
        item.refresh_from_db()
        assert item.content_updated_at > OLD

    def test_update_fields_save_persists_date(self, item):
        item.answer = "<p>New</p>"
        item.save(update_fields=["answer"])
        assert FaqItem.objects.get(pk=item.pk).content_updated_at > OLD

    def test_no_op_save_after_refresh_keeps_date(self, item):
        FaqItem.objects.filter(pk=item.pk).update(answer="<p>Written elsewhere</p>")
        item.refresh_from_db()
        item.save()
        assert FaqItem.objects.get(pk=item.pk).content_updated_at == OLD

    def test_unsaved_text_outside_update_fields_keeps_date(self, item):
        item.answer = "<p>Not written</p>"
        item.position = 3
        item.save(update_fields=["position"])
        assert FaqItem.objects.get(pk=item.pk).content_updated_at == OLD

    def test_text_change_on_deferred_instance_moves_date(self, item):
        partial = FaqItem.objects.only("pk", "position").get(pk=item.pk)
        partial.answer = "<p>New</p>"
        partial.save()
        stored = FaqItem.objects.get(pk=item.pk)
        assert stored.answer == "<p>New</p>"
        assert stored.content_updated_at > OLD

    def test_line_ending_change_keeps_date(self, item):
        FaqItem.objects.filter(pk=item.pk).update(answer="<p>One</p>\n<p>Two</p>")
        item = FaqItem.objects.get(pk=item.pk)
        item.answer = "<p>One</p>\r\n<p>Two</p>"
        item.save()
        assert FaqItem.objects.get(pk=item.pk).content_updated_at == OLD

    def test_url_key_change_keeps_date(self, item):
        item.url_key = "renamed"
        item.save()
        item.refresh_from_db()
        assert item.content_updated_at == OLD

    def test_reorder_keeps_date(self, item):
        item_service.reorder_items(ordered_pks=[item.pk])
        item.refresh_from_db()
        assert item.content_updated_at == OLD

    def test_translation_change_moves_only_translation(self, item, t9n):
        t9n.answer = "A PL v2"
        t9n.save()
        t9n.refresh_from_db()
        item.refresh_from_db()
        assert t9n.content_updated_at > OLD
        assert item.content_updated_at == OLD


@pytest.mark.django_db
def test_migration_backfills_from_modified_at(item, t9n):
    for model in (FaqItem, FaqItemT9N):
        model.objects.update(modified_at=OLDER)
    import_module("django_faq.migrations.0003_content_updated_at").backfill_from_modified_at(apps, None)
    assert FaqItem.objects.get(pk=item.pk).content_updated_at == OLDER
    assert FaqItemT9N.objects.get(pk=t9n.pk).content_updated_at == OLDER


@pytest.mark.django_db
class TestAdminAPI:
    def _item_url(self, channel, item):
        return f"/api/faq/v2/admin/{channel.idx}/items/{item.pk}/"

    def test_patch_with_unchanged_text_keeps_date(self, admin_client, faq_channel, item):
        """A publish script re-sends every item on every run; that must not look like a revision."""
        payload = {"question": item.question, "answer": item.answer, "short_answer": item.short_answer}
        resp = admin_client.patch(self._item_url(faq_channel, item), payload, format="json")
        assert resp.status_code == 200
        assert FaqItem.objects.get(pk=item.pk).content_updated_at == OLD

    def test_patch_with_new_answer_moves_date(self, admin_client, faq_channel, item):
        resp = admin_client.patch(self._item_url(faq_channel, item), {"answer": "<p>Revised</p>"}, format="json")
        assert resp.status_code == 200
        assert FaqItem.objects.get(pk=item.pk).content_updated_at > OLD

    def test_translation_patch_with_unchanged_text_keeps_date(self, admin_client, faq_channel, item, t9n):
        url = f"{self._item_url(faq_channel, item)}translations/pl/"
        resp = admin_client.patch(url, {"question": "Q PL", "answer": "A PL", "short_answer": "S PL"}, format="json")
        assert resp.status_code == 200
        assert FaqItemT9N.objects.get(pk=t9n.pk).content_updated_at == OLD

    def test_translation_patch_with_new_text_moves_date(self, admin_client, faq_channel, item, t9n):
        url = f"{self._item_url(faq_channel, item)}translations/pl/"
        resp = admin_client.patch(url, {"answer": "A PL v2"}, format="json")
        assert resp.status_code == 200
        assert FaqItemT9N.objects.get(pk=t9n.pk).content_updated_at > OLD

    def test_admin_detail_exposes_dates(self, admin_client, faq_channel, item, t9n):
        resp = admin_client.get(self._item_url(faq_channel, item))
        assert resp.status_code == 200
        body = resp.json()
        assert parse_datetime(body["content_updated_at"]) == OLD
        assert parse_datetime(body["translations"][0]["content_updated_at"]) == OLD


@pytest.mark.django_db
class TestPublicAPI:
    def _get(self, client, channel, item, language=None):
        url = f"/api/faq/v2/{channel.idx}/items/{item.url_key}/"
        resp = client.get(url, {"language": language} if language else None)
        assert resp.status_code == 200
        return parse_datetime(resp.json()["content_updated_at"])

    def test_base_text_returns_item_date(self, api_client, faq_channel, item):
        assert self._get(api_client, faq_channel, item) == OLD

    def test_translated_text_returns_translation_date(self, api_client, faq_channel, item, t9n):
        _backdate(FaqItem, item.pk, OLDER)
        assert self._get(api_client, faq_channel, item, "pl") == OLD

    def test_partial_translation_returns_later_date(self, api_client, faq_channel, item, t9n):
        """An empty translated field falls back to base text, so a newer base text counts too."""
        FaqItemT9N.objects.filter(pk=t9n.pk).update(short_answer="", content_updated_at=OLDER)
        assert self._get(api_client, faq_channel, item, "pl") == OLD

    def test_field_empty_on_both_sides_returns_translation_date(self, api_client, faq_channel, item, t9n):
        """No base text is shown, so a newer base date does not count."""
        FaqItem.objects.filter(pk=item.pk).update(short_answer="")
        FaqItemT9N.objects.filter(pk=t9n.pk).update(short_answer="", content_updated_at=OLDER)
        assert self._get(api_client, faq_channel, item, "pl") == OLDER

    def test_list_carries_date(self, api_client, faq_channel, item):
        resp = api_client.get(f"/api/faq/v2/{faq_channel.idx}/items/")
        assert parse_datetime(resp.json()["results"][0]["content_updated_at"]) == OLD
