# Deployment Guide

The CMS never stores GitHub credentials in browser code.

Required server environment variables:

- `GITHUB_TOKEN`: fine-grained or classic token with workflow-dispatch permission
- `GITHUB_REPOSITORY`: `owner/repository`
- `DJANGO_SECRET_KEY`
- `DJANGO_ALLOWED_HOSTS`
- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`

The CI workflow is `.github/workflows/django.yml`. The Deploy Manager dispatches `deploy.yml` only when those credentials are configured. Production deployment credentials and hosting provider behavior must be supplied before production use.
