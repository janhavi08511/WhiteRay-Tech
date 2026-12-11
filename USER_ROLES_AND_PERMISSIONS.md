# Single-Administrator Security Model

The project has no dashboard roles or user-account management. There is one CMS administrator.

The administrator identity is configured only in `CMS_ADMIN_USERNAME` and `CMS_ADMIN_PASSWORD`, through `company_website/settings.py` or environment variables.

The configured account receives full CMS and deployment access. Other database accounts are inactive and cannot access the dashboard or write APIs.
