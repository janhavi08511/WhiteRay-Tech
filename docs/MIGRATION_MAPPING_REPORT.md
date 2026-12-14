# SQLite-to-Render Migration Mapping

## Scope and evidence

This report uses the verified SQLite snapshot at
[`database_backup/20261214_123437/db.sqlite3`](../database_backup/20261214_123437/db.sqlite3)
and the read-only Render inventory previously reviewed on 2026-12-14. No
production inventory was refreshed during this implementation.

The importer is allowlisted. It never imports users, homepage slides, protected
services/products/team/About/navigation/pages/site settings, activity logs,
demo tracking, migration history, sessions, permissions, or content types.

## Proposed primary-key and foreign-key maps

For the prior Render snapshot, the destination tables for these content groups
were empty. Their source primary keys are therefore proposed unchanged, subject
to a fresh dry run and plan-hash approval immediately before any eventual write.

| Model | SQLite rows | Render rows at snapshot | Proposed mapping/action |
|---|---:|---:|---|
| `content.ContentCategory` | 7 | 0 | Source IDs 1–7 → target IDs 1–7; insert |
| `content.ContentTag` | 23 | 0 | Source IDs 1–23 → target IDs 1–23; insert |
| `content.Article` | 8 | 0 | Source IDs 1–8 → proposed target IDs 1–8; blocked until all image paths are verified in target storage |
| `content.Article.tags` | 24 | 0 | Map by `(article_id, contenttag_id)`; blocked until each article is importable |
| `site_settings.ContactInquiry` | 2 | 0 | Source IDs 1–2 → target IDs 1–2; insert |
| `theme.ThemeSettings` | 2 | 0 | Source IDs 2–3 → target IDs 2–3; insert; ID 3 is active and may change public styling |
| `seo.SEOSettings` | 1 | 0 | Source ID 1 → proposed target ID 1; blocked until its Open Graph image is verified in target storage |

The article author is a foreign key, not an imported account: source user ID 1
maps to the existing Render user ID 1 by username. Passwords, hashes, staff
flags, groups, and permissions are not read or written.

### Article relation map

All eight source articles reference author ID 1. Category and tag mappings below
are conditional on the corresponding records being inserted or matched by the
fresh plan:

| Source article ID | Author map | Category map | Tag IDs: source → proposed target |
|---:|---|---|---|
| 1 | 1 → 1 | 1 → 1 | 1 → 1, 2 → 2, 3 → 3 |
| 2 | 1 → 1 | 2 → 2 | 4 → 4, 5 → 5, 6 → 6 |
| 3 | 1 → 1 | 3 → 3 | 7 → 7, 8 → 8, 9 → 9 |
| 4 | 1 → 1 | 2 → 2 | 4 → 4, 10 → 10, 11 → 11 |
| 5 | 1 → 1 | 4 → 4 | 12 → 12, 13 → 13, 14 → 14 |
| 6 | 1 → 1 | 5 → 5 | 15 → 15, 16 → 16, 17 → 17 |
| 7 | 1 → 1 | 6 → 6 | 18 → 18, 19 → 19, 20 → 20 |
| 8 | 1 → 1 | 7 → 7 | 21 → 21, 22 → 22, 23 → 23 |

The importer serializes this mapping in its dry-run report. For an article with
an occupied primary key but no natural-key collision, it proposes a new key and
uses the remapped category, author, and tag IDs. It never reuses a conflicting
key or changes an existing row.

## Source-schema handling

The SQLite snapshot predates the current model schema. Importable values are
read only from columns present in the source; newly introduced fields use
current Django model defaults. For example, the source lacks the newer article
byline and focus-keyword columns. The source schema is never migrated.

The Render schema already contains the current importer model tables. The
importer verifies target tables and model columns before planning an insert.
It does not run `migrate` or trigger `post_migrate` administrator provisioning.

## Isolated dry-run result

The verified SQLite snapshot was planned against a disposable SQLite database
with the current Django model schema and a test administrator matched by
username. The command made no Render connection and made no writes:

| Action | Count | Records |
|---|---:|---|
| Insert | 34 | 7 categories, 23 tags, 2 inquiries, 2 theme settings |
| Blocked: media | 9 | 8 article rows and 1 SEO row |
| Blocked: dependency | 24 | Article-tag edges whose article rows are media-blocked |
| Conflict | 0 | None in this empty isolated target |
| Update existing records | 0 | Not supported |
| Delete | 0 | Not supported |

The isolated-target PK maps were category 1–7 → 1–7, tag 1–23 → 1–23, and
administrator 1 → 1. Conditional article mappings are 1–8 → 1–8; the SEO
mapping is 1 → 1. These are **not production approvals or a current Render
plan**. Production can have changed since the earlier inventory; a new
read-only plan and its hash must be reviewed before any write.

The source media scan found 30 distinct nonblank file-field values: 27 local
files were present in the verified backup; three values did not resolve to
files. No target media checksums were verified. The isolated plan hash was
`a896de96ab08235b4d7bf3501b41ad6124e7fa598f87932071766f58b03cf9be`; it is
for that disposable target only and must never be used to authorize Render
writes.

The dry-run report contains IDs, actions, reasons, relation maps, and file
checksums only. It deliberately omits inquiry names, addresses, email values,
and messages.
