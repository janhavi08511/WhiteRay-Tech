# Deployment Guide

The CMS never stores GitHub credentials in browser code.

## Vercel

Vercel detects the root `manage.py` and the configured WSGI application, so a
custom `vercel.json` is not required. Django static files are collected during
the Vercel build using `STATIC_ROOT`.

Configure these variables in the Vercel project for each environment you deploy
(Production, and Preview if previews should work). They must be available during
the build as well as at runtime:

- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY`: a long, unique secret
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames, including
  `white-ray-tech-4xev.vercel.app`
- `CMS_ADMIN_USERNAME`: the configured CMS superuser name
- `CMS_ADMIN_PASSWORD`: the configured CMS password (at least 16 characters)
- `DATABASE_URL`: a persistent PostgreSQL connection URL

Vercel provides `VERCEL` and `VERCEL_URL` automatically. The application adds
the current `VERCEL_URL` to `ALLOWED_HOSTS`; it also includes localhost,
`127.0.0.1`, and `white-ray-tech-4xev.vercel.app` by default. Never use
`ALLOWED_HOSTS=*`.

HTTPS CSRF origins are generated from `ALLOWED_HOSTS`. For custom domains, add
each hostname to `DJANGO_ALLOWED_HOSTS`; you may also set
`DJANGO_CSRF_TRUSTED_ORIGINS` to comma-separated HTTPS origins, for example
`https://example.com,https://www.example.com`.

`POSTGRES_URL` is also accepted as a database URL. `DATABASE_URL` or
`POSTGRES_URL` can be replaced with the existing PostgreSQL variables:
`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and
`POSTGRES_PORT`. Production startup fails if no PostgreSQL configuration is
provided, rather than silently using Vercel's temporary local filesystem for
SQLite.

Run database migrations against the configured persistent database before
serving traffic. Vercel's function filesystem is ephemeral; uploaded media
stored under the local `media/` directory will not persist across deployments.
Use durable object storage for production uploads.

For local development, `.env.local` and `.env` are loaded without overriding
environment variables already supplied by the process. `DJANGO_DEBUG` defaults
to `True` locally and remains `False` on Vercel.

## Other deployment integrations

The CI workflow is `.github/workflows/django.yml`. The Deploy Manager dispatches
GitHub workflows only when these credentials are configured:

- `GITHUB_TOKEN`: token with workflow-dispatch permission
- `GITHUB_REPOSITORY`: `owner/repository`

Production deployment credentials and hosting provider behavior must be
configured before production use.
