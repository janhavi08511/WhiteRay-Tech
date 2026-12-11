# Security Checklist

## Single Administrator

- [x] No dashboard roles or public registration
- [x] Only active superuser matching `CMS_ADMIN_USERNAME` can access the CMS
- [x] CMS access is denied when `CMS_ADMIN_PASSWORD` is not configured
- [x] Admin credentials are configured out-of-band and are not rendered to clients
- [x] `configure_cms_admin` sets passwords through Django's password hashers
- [x] Login page no longer resets passwords or deactivates other accounts
- [x] Other accounts are not deleted or deactivated during login
- [x] Dashboard and API writes are protected by authentication and CSRF

## Application

- [x] Login throttling exists (basic per-IP cache limiter)
- [x] Dynamic-page draft previews require the configured administrator
- [x] Public dynamic pages read published snapshots, not draft snapshots
- [x] Studio components use a strict component registry
- [x] Editor payload size and component count are bounded
- [x] Editor colors, links, and text values are validated
- [x] Dynamic page descriptions render with autoescaping
- [x] Upload extension and size validation exists
- [x] Deployment dispatch uses server-side credentials
- [x] Database access uses Django ORM

## Production Configuration

- [x] Production startup rejects a missing `DJANGO_SECRET_KEY`
- [x] Production startup rejects a missing `DJANGO_ALLOWED_HOSTS`
- [x] Production startup requires a strong configured administrator password
- [x] HTTPS redirect and secure cookies enabled when `DEBUG=False`
- [x] HSTS enabled when `DEBUG=False`
- [ ] Configure production secrets in the hosting environment
- [ ] Verify `DEBUG=False`, trusted origins, HTTPS, and PostgreSQL on the target host
- [ ] Run dependency vulnerability scanning
- [ ] Validate file MIME content and image dimensions (extension/size checks alone are incomplete)
- [ ] Conduct an external security review

## Known Limitations

- Development uses a local-only `SECRET_KEY` fallback; never use it outside development.
- Deployment dispatch acceptance is not equivalent to observing workflow completion or verifying a production health check.
- No PostgreSQL service was available for integration testing.
