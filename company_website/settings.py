
"""
Django settings for company_website project.
Django 5.2.x
"""

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv


# =====================================================
# BASE CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

IS_VERCEL = os.environ.get("VERCEL") == "1"

# Load environment files only during local development
if not IS_VERCEL:
    load_dotenv(BASE_DIR / ".env.local", override=False)
    load_dotenv(BASE_DIR / ".env", override=False)


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {
        "true", "1", "yes", "on",
    }


# =====================================================
# SECURITY CONFIGURATION
# =====================================================

DEBUG = False if IS_VERCEL else env_bool("DJANGO_DEBUG", True)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = get_random_secret_key()
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be configured outside development."
        )


# =====================================================
# ALLOWED HOSTS
# =====================================================

DEFAULT_ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",
    "https://whiteray-tech.onrender.com",
    "white-ray-tech-bidk.vercel.app",
]

configured_allowed_hosts = []

for env_name in ("DJANGO_ALLOWED_HOSTS", "ALLOWED_HOSTS"):
    configured_allowed_hosts.extend(
        host.strip()
        for host in os.environ.get(env_name, "").split(",")
        if host.strip()
    )

vercel_url = os.environ.get("VERCEL_URL", "").strip()

ALLOWED_HOSTS = list(dict.fromkeys(
    DEFAULT_ALLOWED_HOSTS
    + configured_allowed_hosts
    + ([vercel_url] if vercel_url else [])
))


# =====================================================
# CSRF CONFIGURATION
# =====================================================

def _https_origins_for_host(host):
    if host.startswith("."):
        domain = host[1:]
        return [
            f"https://{domain}",
            f"https://*{host}",
        ]

    return [f"https://{host}"]


configured_csrf_origins = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]

CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(
    [
        origin
        for host in ALLOWED_HOSTS
        for origin in _https_origins_for_host(host)
    ]
    + configured_csrf_origins
))


# =====================================================
# APPLICATION DEFINITION
# =====================================================

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    "company_website.accounts",
    "company_website.dashboard",
    "company_website.home",
    "company_website.services",
    "company_website.products",
    "company_website.about",
    "company_website.team",
    "company_website.content",
    "company_website.page_builder",
    "company_website.media_manager",
    "company_website.navigation",
    "company_website.theme",
    "company_website.seo",
    "company_website.site_settings",
    "company_website.activity_logs",
]


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


ROOT_URLCONF = "company_website.urls"


TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


WSGI_APPLICATION = "company_website.wsgi.application"


# =====================================================
# DATABASE CONFIGURATION
# Supports:
# 1. Render PostgreSQL on Vercel
# 2. Local PostgreSQL
# 3. Local SQLite fallback
# =====================================================

database_url = (
    os.environ.get("DATABASE_URL")
    or os.environ.get("POSTGRES_URL")
    or ""
).strip()

postgres_db = os.environ.get("POSTGRES_DB", "").strip()


if IS_VERCEL:

    # Production must use hosted PostgreSQL
    if not database_url:
        raise ImproperlyConfigured(
            "DATABASE_URL is required for Vercel production."
        )

    try:
        parsed_database_url = urlparse(database_url)
        database_port = parsed_database_url.port

    except ValueError as exc:
        raise ImproperlyConfigured(
            "DATABASE_URL must be a valid PostgreSQL URL."
        ) from exc

    if (
        parsed_database_url.scheme not in {"postgres", "postgresql"}
        or not parsed_database_url.hostname
        or not parsed_database_url.path.strip("/")
    ):
        raise ImproperlyConfigured(
            "DATABASE_URL must contain a valid PostgreSQL connection."
        )

    if not parsed_database_url.username or not parsed_database_url.password:
        raise ImproperlyConfigured(
            "DATABASE_URL must include database credentials."
        )

    database_query = parse_qs(parsed_database_url.query)

    database_options = {
        key: database_query[key][-1]
        for key in (
            "sslmode",
            "connect_timeout",
            "application_name",
        )
        if key in database_query
    }

    # Require SSL for hosted PostgreSQL
    database_options.setdefault("sslmode", "require")

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed_database_url.path.lstrip("/")),
            "USER": unquote(parsed_database_url.username),
            "PASSWORD": unquote(parsed_database_url.password),
            "HOST": parsed_database_url.hostname,
            "PORT": str(database_port or 5432),
            "OPTIONS": database_options,

            # Serverless connection handling
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": True,
        }
    }


elif database_url:

    # Optional hosted database during local development
    parsed_database_url = urlparse(database_url)

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed_database_url.path.lstrip("/")),
            "USER": unquote(parsed_database_url.username or ""),
            "PASSWORD": unquote(parsed_database_url.password or ""),
            "HOST": parsed_database_url.hostname,
            "PORT": str(parsed_database_url.port or 5432),
            "OPTIONS": {
                "sslmode": "require"
            } if parsed_database_url.scheme in {
                "postgres", "postgresql"
            } and parsed_database_url.query.find("sslmode=require") >= 0 else {},
        }
    }


elif postgres_db:

    # Local PostgreSQL configuration
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": postgres_db,
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", ""),
            "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }


else:

    # SQLite fallback for local development
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# =====================================================
# PRODUCTION CONFIGURATION VALIDATION
# =====================================================

if not DEBUG:

    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            "At least one ALLOWED_HOSTS entry is required."
        )

    if not IS_VERCEL and not database_url and not postgres_db:
        raise ImproperlyConfigured(
            "Configure DATABASE_URL or POSTGRES_DB for production."
        )


# =====================================================
# PASSWORD VALIDATION
# =====================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# =====================================================
# INTERNATIONALIZATION
# =====================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True


# =====================================================
# STATIC AND MEDIA FILES
# =====================================================

STATIC_URL = "/static/"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# =====================================================
# AUTHENTICATION AND CMS
# =====================================================

AUTH_USER_MODEL = "accounts.CustomUser"

CMS_ADMIN_USERNAME = os.environ.get(
    "CMS_ADMIN_USERNAME", "admin"
)

CMS_ADMIN_PASSWORD = os.environ.get("CMS_ADMIN_PASSWORD")

LOGIN_URL = "/admin/"

LOGIN_REDIRECT_URL = "/admin/dashboard/"

SESSION_COOKIE_AGE = 60 * 60 * 8

SESSION_SAVE_EVERY_REQUEST = True

SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = True


# =====================================================
# PRODUCTION SECURITY
# =====================================================

if not DEBUG:

    if not CMS_ADMIN_PASSWORD:
        raise ImproperlyConfigured(
            "CMS_ADMIN_PASSWORD is required in production."
        )

    if len(CMS_ADMIN_PASSWORD) < 16:
        raise ImproperlyConfigured(
            "CMS_ADMIN_PASSWORD must be at least 16 characters."
        )

    SECURE_SSL_REDIRECT = True

    SESSION_COOKIE_SECURE = True

    CSRF_COOKIE_SECURE = True

    SECURE_HSTS_SECONDS = 31536000

    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

    SECURE_HSTS_PRELOAD = True


if IS_VERCEL:
    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )


# =====================================================
# DEFAULT PRIMARY KEY
# =====================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
