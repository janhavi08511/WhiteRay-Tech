"""Settings for tests that must never inherit the development .env database."""

import os

from company_website.settings import *  # noqa: F403


DATABASE_URL = ""
POSTGRES_DB = ""
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("MIGRATION_TEST_SQLITE", ":memory:"),
        "OPTIONS": {"timeout": 30},
    }
}
CMS_ADMIN_PASSWORD = ""
