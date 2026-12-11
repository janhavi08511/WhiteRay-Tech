# WhiteRay Technologies Django CMS

A modular, database-driven Django website and custom administration portal.

## Run locally

```powershell
Copy-Item .env.example .env
# Edit .env and set CMS_ADMIN_PASSWORD to your chosen password.
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Open the public website at `http://127.0.0.1:8000/`.
Open the custom admin portal at `http://127.0.0.1:8000/admin/`.

The database backend is selected by `.env`: when `POSTGRES_DB` is set Django uses PostgreSQL; otherwise it uses SQLite. The `.env` file is the source of the local CMS administrator credentials. Running migrations creates or updates that one configured administrator and hashes the password; no separate setup command or interactive password prompt is needed. Other accounts are not deleted, but only the configured active superuser can access CMS routes. Keep `.env` private and do not commit it.

## PostgreSQL

PostgreSQL support uses the installed `psycopg` driver. To enable it, set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT` in the private `.env`; when `POSTGRES_DB` is set, Django reads and writes all CMS content through PostgreSQL. If it is unset, local development continues to use SQLite.

To copy the current SQLite CMS data to a new PostgreSQL database, first export while SQLite is still selected:

```powershell
python manage.py dumpdata --natural-foreign --natural-primary --exclude=contenttypes --exclude=auth.permission --exclude=admin.logentry --exclude=sessions.session --exclude=accounts.customuser --indent 2 --output sqlite-export.json
```

Then configure PostgreSQL in `.env`, run `python manage.py migrate`, and load the export with `python manage.py loaddata sqlite-export.json`. The configured administrator is recreated by migrations; the CMS content fixture references it by username. Keep the export private, copy the existing `media` files if moving to a different machine, and remove the export after import. Do not commit the export or database credentials.

To replace all rows in the active PostgreSQL database with the supplied CMS JSON backup while keeping the existing schema, validate the file first:

```powershell
python manage.py replace_cms_backup "path\to\cms-data-backup.json" --dry-run
python manage.py replace_cms_backup "path\to\cms-data-backup.json" --replace-all
```

The replacement command requires PostgreSQL, validates every mapped field before writing, and clears/imports rows in one transaction. It preserves the complete source JSON in a draft page's existing JSON field, maps supported content to the existing CMS models, and recreates the configured administrator. Values that exceed existing model field limits are rejected rather than truncated. This replaces database rows, not the database schema or media files.

## Populate editable demo content

After applying migrations, preview the planned records and then seed the local site:

```powershell
python manage.py seed_demo_content --dry-run
python manage.py seed_demo_content
```

This optional command creates a separate illustrative dataset of editable services, conceptual products, fictional team profiles, original articles, about sections, navigation, SEO metadata, a contact page, and locally generated SVG illustrations. It is repeatable and preserves matching content that it did not create. Do not run it when you intend to use the supplied CMS JSON as the site's only content. Use `--force-demo-update` only when you want to restore the command's own marked demo records to their sample values; it does not overwrite unmarked content. The contact form stores submissions in the CMS inquiry manager and does not send email.

All sample statistics, people, product concepts, contact details, and social links are illustrative placeholders. Verify or replace them before publishing the site.

## Single administrator

The CMS has one configured administrator, defined by `CMS_ADMIN_USERNAME` and `CMS_ADMIN_PASSWORD` in `.env`. The password is stored using Django's password hashers and is never editable in the dashboard. Do not commit credentials.

The command does not create, deactivate, or delete other accounts. Other accounts cannot access CMS routes unless they are the configured active superuser.

## Public design and brand settings

Sign in with the configured administrator and open **Theme Settings** at `/admin/themes/`. Create a draft theme, adjust the color palette, typography, layout, and visual effects, then save it. Use **Preview** to view the draft privately on the public pages; visitors continue to see the active theme until you publish the draft. Publishing switches the active theme, while **Reset** activates the built-in defaults and keeps saved drafts.

The theme editor validates colors as six-digit hex values and offers supported system font stacks. In the dashboard, edit **Site Settings** (`/admin/cms/site_settings/`) to set the company name, upload the logo, alternate logo, and favicon, and configure logo dimensions and display mode. Brand image uploads are limited to PNG, JPG/JPEG, or WebP (favicon also accepts ICO) and 5 MB each. Add your own verified brand assets before publishing; the project does not assume generated or sample media is an official logo.

On the homepage, primary and footer navigation links and matching hero calls to action scroll to their sections when those sections are published. The dedicated Services, Products, About, Team, and Contact routes remain available from other pages and by direct URL.

Site Settings also includes visual icon pickers for shared interface icons and About highlights. Service icons are editable in the Services manager, About feature and process-step titles/copy/icons in the About manager, and process heading/visibility/icons in Site Settings. Previously uploaded animated GIFs and their attribution remain active; the Animated Icons and Navigation managers are no longer linked in the admin sidebar. The Media Library supports file deletion; deleting an asset clears its matching website placements and saved draft/history references.

## Core modules

- Public and custom CMS routes
- Services, products, about, team, articles and page builder models
- Database-driven theme and site settings
- Media upload validation
- Publishing, draft, preview and revision structures
- Search, pagination, and single-administrator dashboard access
