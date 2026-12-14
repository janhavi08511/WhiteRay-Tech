# SQLite-to-Render Execution Plan

## Approval boundary

**No content migration has been run against the primary Render database. No
production write is authorized by this plan.** Work in this phase is limited to
the importer implementation, local documentation, and isolated SQLite tests.
Stop here for review; do not run the production apply command until the user
explicitly approves the exact, refreshed plan.

The test-isolation incident described in
[the conflict report](MIGRATION_CONFLICT_REPORT.md#production-test-isolation-incident)
must also be reviewed. The possible Render `test_whiteray_cms` database has not
been inspected or cleaned up.

## Importer behavior

[`scripts/migrate_sqlite_to_render.py`](../scripts/migrate_sqlite_to_render.py)
is an insert-only, allowlisted importer:

- Default mode is read-only dry run. PostgreSQL dry runs set a read-only
  transaction. No `migrate`, `flush`, full-database `loaddata`, or restore is
  called.
- It plans categories, tags, articles, contact inquiries, theme settings, SEO
  settings, and article-tag edges. Protected CMS content and internal Django
  tables are excluded.
- Existing records are never updated or deleted. Exact natural-key matches are
  mapped and skipped; different content on a unique-key match is a conflict.
  Occupied non-unique IDs can be remapped, with supported foreign keys following
  the resulting map.
- The author FK is resolved to the existing user by username. The user table,
  password/hash, permissions, and sessions are never imported or changed.
- Articles and SEO rows with files are blocked unless a local media manifest
  attests that the target object has the identical SHA-256 checksum. The
  manifest must be generated after durable target storage is configured.
- The plan hash covers the source snapshot, target identity, operations,
  mappings, and media-manifest hash. Apply recomputes the plan under table locks
  and aborts if it differs from the reviewed hash.
- PostgreSQL apply requires all of: `--apply`, a matching
  `--approved-plan-sha256`, `--allow-production-writes`, the exact target phrase
  `WRITE TO <database>@<host>`, a new `--report-file`, and a fresh verified
  `--backup-manifest`.
- The report file is first persisted as `prepared` before inserts and changed
  to `apply` after commit. It contains IDs and operations, not inquiry values.
  Imported timestamps are restored only on rows just inserted; the report
  identifies these restorations separately from updates to existing records.
- `manage.py test` now defaults to `company_website.test_settings`, which uses
  SQLite and clears the test admin password setting. The importer’s
  `--target-sqlite` mode also selects that isolated settings module before
  Django setup.

## Dry-run results and proposed production operations

The full verified SQLite backup was planned against a disposable SQLite
database with current model tables and a test administrator. This target was
isolated; it was not Render. Result:

| Action | Count | Proposed records |
|---|---:|---|
| Insert | 34 | Categories IDs 1–7; tags IDs 1–23; inquiries IDs 1–2; themes IDs 2–3 |
| Blocked: media | 9 | Articles IDs 1–8 and SEO settings ID 1 |
| Blocked: dependency | 24 | Article-tag edges |
| Conflict | 0 | No conflicts in the empty isolated target |
| Update existing records | 0 | Importer has no update action |
| Delete | 0 | Importer has no delete action |

The 8 articles are published and each references a local image; importing them
will expose them publicly once their media is approved. Theme ID 3 is active
and may change the live appearance. The two inquiries contain personal data;
the report shows IDs only. The SEO record also references an image.

The source media scan found 30 distinct values, 27 present as files in the
verified media backup, and three unresolved placeholders. No target-file
checksums were verified. The isolated plan hash was
`a896de96ab08235b4d7bf3501b41ad6124e7fa598f87932071766f58b03cf9be`; it is
for the disposable SQLite target only and is not production approval.

The earlier Render snapshot had zero categories/tags/articles/inquiries/theme
settings/SEO rows, so the baseline proposed operations above are additive.
Because no new Render read was made, this is **not** a current production plan.
Before any writes, refresh the inventory with a read-only dry run, review its
complete report, and approve that exact plan hash. Never reuse the isolated
plan hash as production approval.

### Eventual read-only plan command

After explicit authorization for a fresh read-only Render connection, provide
the target URL only through the named environment variable (never as a
command-line argument):

```powershell
$env:MIGRATION_TARGET_DATABASE_URL = '<explicit Render PostgreSQL URL>'
python scripts\migrate_sqlite_to_render.py `
  --source database_backup\20261214_123437\db.sqlite3 `
  --target-url-env MIGRATION_TARGET_DATABASE_URL `
  --dry-run `
  --report-file .\migration-plan-review.json
```

The output includes the host/database identity, operations, PK/FK mappings,
conflicts, media blockers, and `plan_sha256`. Review the whole report and
confirm that the target identity is correct. The URL and its password are not
printed.

## Media storage prerequisite

Current settings use `FileSystemStorage` at `MEDIA_ROOT` (`media/`). No durable
Render disk or external media backend was verified. Do not upload or import
media yet.

Recommended: use an S3-compatible object store for durable, deploy-independent
media; configure credentials only as protected deployment environment
variables. A Render persistent disk mounted at `MEDIA_ROOT` is an alternative
for a single service instance, but couples storage to that service and is less
suitable for horizontal scaling. If choosing a persistent disk, verify its
mount and backup policy before copying files.

The source backup contains 27 referenced files on disk and three unresolved
placeholder values. The previous inventory found three Render slide paths in
the local backup. Copy only files approved by a path/checksum manifest; never
overwrite an existing Render object with a different checksum. The importer
does not upload media or create `MediaAsset` rows.

Media manifest format:

```json
{
  "storage": "operator-verified persistent storage identifier",
  "verified_at": "2026-12-14T12:00:00Z",
  "files": [
    {
      "path": "content/example.webp",
      "sha256": "<64-character SHA-256 read back from target storage>"
    }
  ]
}
```

Each included checksum must match the corresponding local source file. Do not
create this manifest until target storage has been configured and each object
has been read back and checked.

## Backup, transaction, and rollback gates

Before any PostgreSQL apply:

1. Rotate any database credential exposed earlier in the conversation, then
   configure the replacement only in a protected environment variable.
2. Resolve and review the test-isolation incident; do not let the importer
   inspect or delete the possible `test_whiteray_cms` database.
3. Configure and verify persistent media storage and its backup policy.
4. Produce a fresh Render PostgreSQL backup no more than 24 hours old. Verify
   its SHA-256 and test a restore into a separate database. A manifest is
   required with the exact target `database` and `host`, ISO-8601 `created_at`,
   `backup_path`, `sha256`, `"restore_tested": true`, and nonempty
   `rollback_steps`.
5. Run a fresh dry run, review the report and operation totals, and explicitly
   approve its exact plan hash. Any source, target, or media change requires a
   new dry run and approval.
6. Freeze CMS writes for the migration window. Apply is one database
   transaction with locks on the import tables. On any failure before commit,
   the transaction rolls back. The script inserts only `INSERT` operations.
7. Verify row counts, all FK/M2M mappings, target media checksums, and that
   existing protected Render rows are unchanged. Keep the final apply report
   and backup manifest with the migration record.

Backup-manifest shape:

```json
{
  "database": "<target database name>",
  "host": "<target database host>",
  "created_at": "2026-12-14T12:00:00Z",
  "backup_path": "C:\\secure-backups\\render-before-migration.dump",
  "sha256": "<64-character SHA-256>",
  "restore_tested": true,
  "rollback_steps": [
    "Restore this backup into a new database.",
    "Verify the restored application and media.",
    "Cut over only after separate approval."
  ]
}
```

After commit, the safest rollback is to restore the verified backup to a new
database and cut over under separate approval. Do not overwrite the live
database with a restore while new CMS activity is occurring. The apply report
also records inserted primary keys for reconciliation; no automatic deletion
or rollback command is provided.

## Eventual production apply command (not authorized)

Only after every gate above and explicit user approval, the reviewed report
would be applied with a **new** local report path:

```powershell
$env:MIGRATION_TARGET_DATABASE_URL = '<explicit Render PostgreSQL URL>'
python scripts\migrate_sqlite_to_render.py `
  --source database_backup\20261214_123437\db.sqlite3 `
  --target-url-env MIGRATION_TARGET_DATABASE_URL `
  --media-manifest .\verified-media-manifest.json `
  --apply `
  --approved-plan-sha256 '<hash from the reviewed Render dry run>' `
  --allow-production-writes `
  --confirm-production-writes 'WRITE TO <database>@<host>' `
  --backup-manifest .\verified-render-backup.json `
  --report-file .\migration-apply-record.json
```

Do not run this command now. The database credential, media backend, verified
backup manifest, refreshed production plan, and explicit production-write
approval are all prerequisites.
