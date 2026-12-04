from .base import *

DEBUG = True

# In local development, if PostgreSQL is stopped or unavailable, allow SQLite fallback for unit tests/smoke tests
if env.bool("USE_SQLITE_FOR_TESTS", default=False):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {
                "timeout": 30,
            },
        }
    }

# Use real SMTP automatically when EMAIL_HOST is configured in .env; otherwise log to console
if not EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
