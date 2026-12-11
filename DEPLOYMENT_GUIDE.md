# Deployment Guide

The CMS never stores GitHub credentials in browser code.

## Vercel

Vercel detects the root `manage.py` and the configured WSGI application, so a
custom `vercel.json` is not required. Django static files are collected during
the Vercel build using `STATIC_ROOT`.

Configure these required variables in Vercel for every environment you deploy
(Production, and Preview if previews should work). They must be available while
Vercel imports Django settings during the build:

- `DJANGO_SECRET_KEY`: a long, unique secret
- `DJANGO_ALLOWED_HOSTS`: comma-separated hostnames, including
  `white-ray-tech-4xev.vercel.app`
- `CMS_ADMIN_PASSWORD`: the configured CMS password, at least 16 characters
- A PostgreSQL configuration: `DATABASE_URL` or `POSTGRES_URL`, or all of
  `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_HOST`

Missing or weak production secrets fail startup with an error naming the
environment variable, never its value. Set `CMS_ADMIN_PASSWORD` as a Vercel
Environment Variable (not only in a local `.env` file), select the deployment
environment, and redeploy after changing it.

Optional variables:

- `DJANGO_DEBUG`: Vercel always forces `DEBUG=False`; locally this controls
  debug mode and defaults to `True`.
- `DJANGO_CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins. HTTPS origins
  are generated from `DJANGO_ALLOWED_HOSTS` when this is not set.
- `CMS_ADMIN_USERNAME`: defaults to `admin`; set it to the existing configured
  CMS superuser name when different.
- `POSTGRES_PORT`: defaults to `5432` when using split PostgreSQL variables.

Vercel provides `VERCEL` and `VERCEL_URL` automatically. The application adds
the current `VERCEL_URL` to `ALLOWED_HOSTS`; it also includes localhost,
`127.0.0.1`, and `white-ray-tech-4xev.vercel.app` by default. Never use
`ALLOWED_HOSTS=*`.

HTTPS CSRF origins are generated from `ALLOWED_HOSTS`. For custom domains, add
each hostname to `DJANGO_ALLOWED_HOSTS`; you may also set
`DJANGO_CSRF_TRUSTED_ORIGINS` to comma-separated HTTPS origins, for example
`https://example.com,https://www.example.com`.

Vercel does not load `.env` or `.env.local`; those files are loaded only for
local development, and process environment variables take precedence. `.env`
files, `.vercel/`, private key files, and `staticfiles/` are excluded by
`.gitignore`.

The project has no configured email, Cloudinary, or S3 storage integration, so
no related credentials are required. The Deploy Manager optionally uses
`GITHUB_TOKEN` and `GITHUB_REPOSITORY` to dispatch GitHub Actions workflows.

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
