# API Documentation

Base URL: `/api/v1/`

## Public GET endpoints

- `/api/v1/pages/`
- `/api/v1/services/`
- `/api/v1/products/`
- `/api/v1/team/`
- `/api/v1/content/`
- `/api/v1/navigation/`

List endpoints support `?page=N`. Search is available for pages with `?q=`.

## Create page

`POST /api/v1/pages/`

Requires an authenticated CMS session and CSRF protection.

```json
{
  "title": "Cloud Solutions",
  "slug": "cloud-solutions",
  "url_path": "/solutions/cloud/",
  "description": "Cloud engineering services",
  "status": "draft",
  "seo_title": "Cloud Solutions",
  "seo_description": "Cloud engineering services"
}
```

The single configured administrator is required for writes. Public GET responses exclude drafts and unpublished pages.
