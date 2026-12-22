# Changelog

## 2.2.0 — 2026-12-22

### Added

- `content_updated_at` on `FaqItem` and `FaqItemT9N`: when the question, answer or short answer last changed.
  It moves only when the text differs from the stored one in more than whitespace, so a reorder, an activation or a
  rewrite of the same text keeps it. `QuerySet.update()`, `bulk_update()` and `loaddata` bypass it; `image` does not
  count. Migration `0003` fills existing rows from `modified_at`.
- The public item response returns `content_updated_at` for the text it resolved: the date of the requested
  translation, the default-language translation or the base item, or the later of the translation and base dates when
  base text fills an empty translated field. Deleting a translation can move it back. The admin item and translation
  responses return it too.
- `item_service.resolve_translation()` is the one source of a page's texts, `url_key` and date; django-sitemap reads
  `lastmod` from it.

### Fixed

- Public API: an item without a translation in the requested language returned the `url_key` of the channel's
  default-language translation, and fetching that slug in the requested language gave 404. It now returns the base
  `url_key`, also in `prev` and `next`.

## 2.1.2 — 2026-11-29

### Changed

- The OpenAPI examples of channel identifiers read `example-store`, a neutral name.

## 2.1.1 — 2026-11-18

- Require `Pillow>=13.0.0` (fixes known Pillow CVEs; Pillow 13 requires Python 3.11+).

## 2.1.0 — 2026-10-12

- Access: the module declares its own access areas on its AppConfig and its admin views (copied from the
  entirius-django-access defaults; behaviour unchanged).
- OpenAPI: the three paginated lists are generated as `…_list` operations and document their paginated response;
  every operation and the storefront path parameters have a description. Metadata only.
- Optional sibling apps that are installed but not enabled no longer crash imports (`RuntimeError` is caught like
  `ImportError`).

## 2.0.0 — 2026-07-10

- Initial public release: structured Q&A with groups, per-language T9N
  (question / answer / short_answer / url_key), soft entity associations
  (PIM products and categories, ContentDB posts and pages), and channel
  scoping (Pattern 2).
- Admin v2 API (JWT + IsAdminUser) and public API with 3-level translation
  fallback, `?search=` and allowlisted `?sort=`.
- `alternates` per-locale slug map for hreflang, and `prev`/`next` neighbour
  links on item retrieve for in-topic navigation.
- Grouped CSV import via the `import_faq` management command.
- Migrations squashed into a single initial migration for the Entirius epoch.
