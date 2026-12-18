
"""
Django settings for company_website project.
Django 5.2.x
Supports:
- Local development
- Render deployment
- Vercel deployment
- PostgreSQL
- SQLite local fallback
"""

import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv


# =====================================================
# 1. BASE CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

IS_VERCEL = os.getenv("VERCEL", "").lower() == "1"

IS_RENDER = bool(
    os.getenv("RENDER_SERVICE_ID")
    or os.getenv("RENDER_EXTERNAL_HOSTNAME")
)

IS_HOSTED = IS_RENDER or IS_VERCEL

# Load .env files only during local development
if not IS_HOSTED:
    load_dotenv(BASE_DIR / ".env.local", override=False)
    load_dotenv(BASE_DIR / ".env", override=False)


def env_bool(name, default=False):
    return os.getenv(name, str(default)).strip().lower() in {
        "true", "1", "yes", "on"
    }


CLOUDINARY_URL = os.getenv("CLOUDINARY_URL", "").strip()
USE_CLOUDINARY_STORAGE = bool(CLOUDINARY_URL)

if IS_HOSTED and not USE_CLOUDINARY_STORAGE:
    raise ImproperlyConfigured(
        "CLOUDINARY_URL is required for hosted media storage."
    )


# =====================================================
# 2. DEBUG AND SECRET KEY
# =====================================================

DEBUG = env_bool("DJANGO_DEBUG", not IS_HOSTED)

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "").strip()

if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = get_random_secret_key()
    else:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be configured in production."
        )


# =====================================================
# 3. ALLOWED HOSTS
# =====================================================

DEFAULT_ALLOWED_HOSTS = [
    "localhost",
    "127.0.0.1",

    # Render
    "whiteray-tech.onrender.com",

    # Vercel
    "https://white-ray-tech.vercel.app/",

    # Custom domain
    "whiteraystech.in",
    "www.whiteraystech.in",
]


def normalize_host(host):
    """
    Convert URLs into valid Django host entries.
    ALLOWED_HOSTS must not contain http:// or https://.
    """
    host = host.strip()

    if not host:
        return ""

    if "://" in host:
        host = urlparse(host).hostname or ""

    return host.strip().lower().rstrip(".")


configured_hosts = []

for env_name in ("DJANGO_ALLOWED_HOSTS", "ALLOWED_HOSTS"):
    configured_hosts.extend(
        normalize_host(host)
        for host in os.getenv(env_name, "").split(",")
        if normalize_host(host)
    )


vercel_url = normalize_host(os.getenv("VERCEL_URL", ""))

render_hostname = normalize_host(
    os.getenv("RENDER_EXTERNAL_HOSTNAME", "")
)

ALLOWED_HOSTS = list(dict.fromkeys(
    DEFAULT_ALLOWED_HOSTS
    + configured_hosts
    + ([vercel_url] if vercel_url else [])
    + ([render_hostname] if render_hostname else [])
))


# =====================================================
# 4. CSRF CONFIGURATION
# =====================================================

DEFAULT_CSRF_ORIGINS = [
    "https://whiteray-tech.onrender.com",
    "https://whiteraystech.in",
    "https://www.whiteraystech.in",
    "https://white-ray-tech.vercel.app",
]


def normalize_origin(origin):
    origin = origin.strip().rstrip("/")

    if not origin:
        return ""

    parsed = urlparse(origin)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ImproperlyConfigured(
            f"Invalid CSRF trusted origin: {origin}"
        )

    return origin


configured_csrf_origins = [
    normalize_origin(origin)
    for origin in os.getenv(
        "DJANGO_CSRF_TRUSTED_ORIGINS", ""
    ).split(",")
    if origin.strip()
]

CSRF_TRUSTED_ORIGINS = list(dict.fromkeys(
    DEFAULT_CSRF_ORIGINS + configured_csrf_origins
))


# =====================================================
# 5. APPLICATION DEFINITION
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

if USE_CLOUDINARY_STORAGE:
    INSTALLED_APPS += ["cloudinary_storage", "cloudinary"]


# =====================================================
# 6. MIDDLEWARE
# =====================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # Static file serving on Render/Vercel
    "whitenoise.middleware.WhiteNoiseMiddleware",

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
# 7. DATABASE CONFIGURATION
# =====================================================

DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or os.getenv("POSTGRES_URL")
    or ""
).strip()

POSTGRES_DB = os.getenv("POSTGRES_DB", "").strip()

if DATABASE_URL:

    try:
        parsed_db = urlparse(DATABASE_URL)
        database_port = parsed_db.port

    except ValueError as exc:
        raise ImproperlyConfigured(
            "Invalid DATABASE_URL configuration."
        ) from exc

    if parsed_db.scheme not in ("postgres", "postgresql"):
        raise ImproperlyConfigured(
            "DATABASE_URL must use PostgreSQL."
        )

    if not parsed_db.hostname or not parsed_db.path.strip("/"):
        raise ImproperlyConfigured(
            "DATABASE_URL must contain a database name and hostname."
        )

    if not parsed_db.username or not parsed_db.password:
        raise ImproperlyConfigured(
            "DATABASE_URL must include database credentials."
        )

    database_query = parse_qs(parsed_db.query)

    database_options = {
        key: database_query[key][-1]
        for key in (
            "sslmode",
            "connect_timeout",
            "application_name",
        )
        if key in database_query
    }

    if env_bool("DB_SSL_REQUIRE", not DEBUG):
        database_options.setdefault("sslmode", "require")

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed_db.path.lstrip("/")),
            "USER": unquote(parsed_db.username),
            "PASSWORD": unquote(parsed_db.password),
            "HOST": parsed_db.hostname,
            "PORT": str(database_port or 5432),
            "OPTIONS": database_options,
            "CONN_MAX_AGE": 0 if IS_VERCEL else 600,
            "CONN_HEALTH_CHECKS": True,
        }
    }

elif POSTGRES_DB:

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": POSTGRES_DB,
            "USER": os.getenv("POSTGRES_USER", "postgres"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
            "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
        }
    }

else:

    if IS_HOSTED:
        raise ImproperlyConfigured(
            "DATABASE_URL is required for hosted production deployment."
        )

    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# =====================================================
# 8. PRODUCTION VALIDATION
# =====================================================

if not DEBUG:

    if not SECRET_KEY:
        raise ImproperlyConfigured(
            "Production SECRET_KEY is missing."
        )

    if not ALLOWED_HOSTS:
        raise ImproperlyConfigured(
            "Production ALLOWED_HOSTS is empty."
        )

    if not DATABASE_URL and not POSTGRES_DB:
        raise ImproperlyConfigured(
            "Production PostgreSQL configuration is missing."
        )


# =====================================================
# 9. PASSWORD VALIDATION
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
# 10. INTERNATIONALIZATION
# =====================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# =====================================================
# 11. STATIC FILES
# =====================================================

STATIC_URL = "/static/"

STATICFILES_DIRS = (
    [BASE_DIR / "static"]
    if (BASE_DIR / "static").is_dir()
    else []
)

STATIC_ROOT = BASE_DIR / "staticfiles"

STORAGES = {
    "default": {
        "BACKEND": (
            "cloudinary_storage.storage.MediaCloudinaryStorage"
            if USE_CLOUDINARY_STORAGE
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "raw_media": {
        "BACKEND": (
            "cloudinary_storage.storage.RawMediaCloudinaryStorage"
            if USE_CLOUDINARY_STORAGE
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "staticfiles": {
        "BACKEND": (
            "whitenoise.storage.CompressedManifestStaticFilesStorage"
            if not DEBUG
            else "django.contrib.staticfiles.storage.StaticFilesStorage"
        ),
    },
}


# =====================================================
# 12. MEDIA FILES
# =====================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# =====================================================
# 13. AUTHENTICATION AND CMS
# =====================================================

AUTH_USER_MODEL = "accounts.CustomUser"

CMS_ADMIN_USERNAME = os.getenv(
    "CMS_ADMIN_USERNAME", "admin"
)

CMS_ADMIN_PASSWORD = os.getenv("CMS_ADMIN_PASSWORD")

LOGIN_URL = "/admin/"

LOGIN_REDIRECT_URL = "/admin/dashboard/"

SESSION_COOKIE_AGE = 60 * 60 * 8

SESSION_SAVE_EVERY_REQUEST = True

SESSION_COOKIE_HTTPONLY = True

CSRF_COOKIE_HTTPONLY = True


# =====================================================
# 14. PRODUCTION SECURITY
# =====================================================

if not DEBUG:

    if not CMS_ADMIN_PASSWORD:
        raise ImproperlyConfigured(
            "CMS_ADMIN_PASSWORD is required in production."
        )

    if len(CMS_ADMIN_PASSWORD) < 8:
        raise ImproperlyConfigured(
            "CMS_ADMIN_PASSWORD must be at least 8 characters."
        )

    SECURE_PROXY_SSL_HEADER = (
        "HTTP_X_FORWARDED_PROTO",
        "https",
    )

    SECURE_SSL_REDIRECT = True

    SESSION_COOKIE_SECURE = True

    CSRF_COOKIE_SECURE = True

    SESSION_COOKIE_SAMESITE = "Lax"

    CSRF_COOKIE_SAMESITE = "Lax"

    SECURE_CONTENT_TYPE_NOSNIFF = True

    SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

    X_FRAME_OPTIONS = "DENY"

    SECURE_HSTS_SECONDS = 31536000

    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

    # Enable preload only after verifying all subdomains support HTTPS.
    SECURE_HSTS_PRELOAD = False


# =====================================================
# 15. DEFAULT PRIMARY KEY
# =====================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,

    "formatters": {
        "verbose": {
            "format": (
                "{asctime} {levelname} "
                "{name} {message}"
            ),
            "style": "{",
        },
    },

    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },

    "loggers": {
        "django.request": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
        "django.server": {
            "handlers": ["console"],
            "level": "ERROR",
            "propagate": False,
        },
    },
}
