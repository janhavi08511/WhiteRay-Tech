# Technical Architecture

The project is a modular Django 5.2 application using server-rendered templates.

## Layers

- Public site: `company_website/*/views.py` and `templates/public/`
- Custom CMS: `company_website/dashboard/`
- Domain models: Django apps under `company_website/`
- Dynamic pages: `company_website/page_builder/`
- JSON API: `company_website/api_views.py` and `company_website/api_urls.py`
- Static assets: `static/`

## Publishing

Draft content is stored in CMS models or `draft_config`. Published dynamic pages require `status='published'` and an optional future `scheduled_at` date must have passed. Section drafts are stored by transaction and recorded as revisions.

## Deployment

Database publishing is separate from code deployment. GitHub Actions dispatch is performed only by server-side code using environment credentials. The Deployment Manager records dispatch and failure status.
