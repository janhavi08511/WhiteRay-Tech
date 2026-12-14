# SQLite-to-Render Conflict Report

## Status

This is a report of the previously reviewed read-only snapshot, not a refreshed
production inventory. No CMS content importer was run against Render. Protected
Render content remains excluded from the importer.

Earlier work in this conversation had already merged the supplied CMS JSON and
added the homepage-slider schema/content to the database later identified as
Render. Those records—including the `source-content-backup` draft and three
slides—are treated as pre-existing target data and must be preserved.

## Record conflicts

| Area | Snapshot comparison | Migration handling |
|---|---|---|
| Administrator | Same username/key, different password hashes | Match source author FKs to the existing user by username. Never import or update users, passwords, groups, or permissions. |
| Services | SQLite 8 / Render 6. All six shared IDs have changed titles; five also have different slugs. SQLite IDs 7–8 are additional rows. | Entire model is excluded. No overwrite or automatic duplicate creation. |
| Products | 3 on each side. IDs 1–2 differ in product identity/name/slug; ID 3 matches. | Entire model and product images are excluded. |
| Team | All five shared IDs have different profile identities/content. | Entire model is excluded. |
| About sections | SQLite 14 / Render 12. Shared IDs carry different titles/types/order. Both sides include five process steps with overlapping purpose; other sections include statistics/history/achievements and mission/vision/value content. | Entire model is excluded pending explicit content decisions. |
| Navigation | Six shared IDs differ in order and/or label/URL. SQLite has `Products` where Render has `Projects`, and `Content` where Render has `Contact`. SQLite also has a `/contact/` item duplicating Render’s Contact path and child links that do not match several Render slugs. | Entire model is excluded; preserve target labels, ordering, and URLs. |
| Pages | Render has a draft `source-content-backup` page and published Contact page. SQLite Contact has a slug/path already present on Render. | Pages are excluded. |
| Page sections/revisions | SQLite has seven sections and six revisions; Render Contact has one section. The local Contact section at order 0 conflicts; adding the other six would change the published page. | Sections/revisions are excluded until page and section-level changes are explicitly approved. |
| Homepage | One row on each side; the hero heading differs. SQLite has no `HomeHeroSlide` table/data; Render has three existing slides. | Homepage and slides are excluded; preserve Render content. |
| Site settings | One row on each side. Local company name is populated while Render’s is blank; contact-email values differ. | Settings are excluded; no field-level merge. |
| Theme settings | SQLite 2 / Render 0. Local IDs are 2 (inactive) and 3 (active). | Eligible insert-only rows; active ID 3 may change the live appearance and is clearly flagged in the dry run. |
| SEO settings | SQLite 1 / Render 0. The source row references an Open Graph image. | Blocked until that exact file is verified in durable target storage. |
| Articles/categories/tags | SQLite 8 published articles, 7 categories, 23 tags, and 24 tag edges; the reviewed Render snapshot had zero in these tables. | Additive candidates. Categories/tags are insertable; articles and edges are blocked by media verification. |
| Contact inquiries | SQLite 2 / Render 0. | Insert-only candidates. Reports redact personal field values. |

## Unique keys and internal tables

- `Page.slug='contact'` and `Page.url_path='/contact/'` already identify the
  Render Contact page (target ID 2); the local Contact page must not be inserted
  as a duplicate.
- Shared IDs in services/products/team/About/navigation/pages are not treated
  as identity. The importer will not update them based on a primary-key match.
- Content-category and tag names/slugs and article slugs are checked
  independently. A matching unique key with different content is reported as
  `CONFLICT`, never overwritten. An occupied primary key with no unique-key
  collision may be remapped and all supported foreign keys follow that map.
- The source and target have different migration histories and 21
  `ContentType` natural-key conflicts. Django migrations, content types,
  permissions, sessions, and activity history are not content-import inputs.
- Activity logs (15 local rows) and demo-content tracking records (110 local
  rows) remain excluded until generic references are mapped. They are never
  blindly copied.

## Schema and media conflicts

- The source backup has 34 tables and 43 migration rows; the Render snapshot has
  39 tables and 74 migration rows. The source lacks five current model tables
  and newer columns in `HomePage`, services, products, articles, and site
  settings. The importer maps only fields present in the source and does not
  migrate either database.
- Current storage settings use Django `FileSystemStorage` under `MEDIA_ROOT`.
  The Render inventory did not establish that this directory is on a persistent
  disk. Do not rely on ephemeral application storage for migrated assets.
- A current-model scan found 30 distinct nonblank file-field values: 27 files
  exist in the verified local media backup; three values are unresolved
  placeholders (`alternative_logo`, `hero_background_image`, and `icon_image`).
  The eight article images and the SEO Open Graph image do exist locally, but
  none has been verified in target storage.
- The three existing Render slide paths were present in the local media backup.
  Their target objects must be checksum-checked and never overwritten if the
  target checksum differs.

## Production test-isolation incident

During Phase 3, before the isolated settings module was added, a test command
resolved Django through `.env` to the Render PostgreSQL server and database
`whiteray_cms`:

1. A Django test run created `test_whiteray_cms`, applied migrations, ran the
   tests, and reported destroying the test database.
2. A later `--keepdb` run reported using and preserving `test_whiteray_cms`.
   It may remain as a migrated test database on the Render cluster. It was not
   inspected or removed; do not assume its current state.
3. A separate disposable-schema command also resolved to `whiteray_cms` and
   attempted its first `CREATE TABLE`. It stopped because `django_content_type`
   already existed; no successful table creation was reported.

No CMS import was applied to the primary Render content database. No further
Render connections or cleanup attempts were made after detecting this. The
user directed that work continue offline only; any review or cleanup of the
test database requires separate explicit authorization. Future test commands
now default to the isolated SQLite settings module.
