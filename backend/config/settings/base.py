import importlib.util
import os
from pathlib import Path

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DEBUG=(bool, False),
    DJANGO_DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1", "testserver"]),
    DJANGO_SECRET_KEY=(str, "insecure-dev-key-change-this-in-production-validation-smsindiahub-2026"),
)

# Read .env file if it exists (check backend root or project root)
# Always refresh from .env on Django StatReloader child restarts (RUN_MAIN=true)
root_env = BASE_DIR.parent / ".env"
backend_env = BASE_DIR / ".env"
_reload_env = os.environ.get("RUN_MAIN") == "true"
if backend_env.exists():
    environ.Env.read_env(str(backend_env), overwrite=_reload_env)
elif root_env.exists():
    environ.Env.read_env(str(root_env), overwrite=_reload_env)

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DEBUG", default=env.bool("DJANGO_DEBUG", default=False))
ALLOWED_HOSTS = env.list(
    "ALLOWED_HOSTS",
    default=env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1", "testserver"]),
)

# Application definition
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",
    "drf_spectacular",
]

LOCAL_APPS = [
    "common",
    "apps.accounts",
    "apps.tenants",
    "apps.applications",
    "apps.api_keys",
    "apps.otp",
    "apps.delivery",
    "apps.providers",
    "apps.templates",
    "apps.wallet",
    "apps.pricing",
    "apps.reporting",
    "apps.audit",
    "apps.telephony",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    *(["whitenoise.middleware.WhiteNoiseMiddleware"] if importlib.util.find_spec("whitenoise") else []),
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Database Configuration (PostgreSQL 18 / 16)
DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default="postgresql://validation_admin:validation_secure_pass_2026@localhost:5432/validation_smsindiahub",
    )
}

# Cache Configuration (Redis)
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": env("REDIS_URL", default="redis://localhost:6379/1"),
    }
}

# Custom User Model
AUTH_USER_MODEL = "accounts.User"

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# Internationalization
LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Kolkata"
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Disable APPEND_SLASH to allow REST APIs to accept both trailing and non-trailing slash POST requests safely
APPEND_SLASH = False

# Django REST Framework
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.api_keys.authentication.ApiKeyAuthentication",
        "apps.accounts.authentication.CsrfExemptSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "EXCEPTION_HANDLER": "common.exceptions.custom_exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
}

# OpenAPI / drf-spectacular Documentation
SPECTACULAR_SETTINGS = {
    "TITLE": "Validation.SMSIndiaHub.in API",
    "DESCRIPTION": "Unified OTP Authentication & Verification SaaS API Documentation",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# CORS & CSRF Configuration (configurable for production domains via .env)
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
)
CORS_ALLOW_CREDENTIALS = True
CSRF_TRUSTED_ORIGINS = env.list(
    "CSRF_TRUSTED_ORIGINS",
    default=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
TRUSTED_PROXY_IPS = env.list("TRUSTED_PROXY_IPS", default=["127.0.0.1", "::1"])

# Webhook & Admin Purge Security Secrets (optional in local/test; enforced in production)
WEBHOOK_SHARED_SECRET = env("WEBHOOK_SHARED_SECRET", default="")
DLR_WEBHOOK_SECRET = env("DLR_WEBHOOK_SECRET", default="")
MISSED_CALL_WEBHOOK_SECRET = env("MISSED_CALL_WEBHOOK_SECRET", default="")
WEBHOOK_REQUIRE_SECRET = env.bool("WEBHOOK_REQUIRE_SECRET", default=False)
AUDIT_PURGE_SECRET = env("AUDIT_PURGE_SECRET", default="")
WHATSAPP_ALLOWED_HOSTS = env.list(
    "WHATSAPP_ALLOWED_HOSTS",
    default=["omni.smsindiahub.in", "graph.facebook.com"],
)

# Celery Configuration
CELERY_BROKER_URL = env(
    "CELERY_BROKER_URL", default="amqp://validation_rabbit:validation_rabbit_pass_2026@localhost:5672//"
)
CELERY_RESULT_BACKEND = env("REDIS_URL", default="redis://localhost:6379/2")
CELERY_TIMEZONE = "Asia/Kolkata"
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"

# OTP Security Pepper
OTP_SECRET_PEPPER = env("OTP_SECRET_PEPPER", default="insecure-dev-pepper-change-in-production")

# OTP Envelope Encryption (AES-256-GCM)
# Keys are strictly separated from Django SECRET_KEY
OTP_ENCRYPTION_KEY = env("OTP_ENCRYPTION_KEY", default="0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
OTP_ACTIVE_KEY_VERSION = env.int("OTP_ACTIVE_KEY_VERSION", default=1)
OTP_ENCRYPTION_KEYS = {
    1: OTP_ENCRYPTION_KEY,
}

# Two Original Root Administrators (Only these 2 identities are authorized to provision additional Admins)
ORIGINAL_ROOT_ADMIN_EMAILS = [
    email.strip().lower()
    for email in env(
        "ORIGINAL_ROOT_ADMIN_EMAILS",
        default="info@smsindiahub.in,director@smsindiahub.in",
    ).split(",")
    if email.strip()
]

# Platform Notification Email / SMTP Configuration
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="support@cwtipl.com")
ADMIN_NOTIFICATION_EMAIL = env("ADMIN_NOTIFICATION_EMAIL", default="info@smsindiahub.in")
PLATFORM_PORTAL_URL = env(
    "PLATFORM_PORTAL_URL",
    default=env("PORTAL_LOGIN_URL", default="https://validation.smsindiahub.in"),
)
PLATFORM_SUPPORT_EMAIL = env("PLATFORM_SUPPORT_EMAIL", default="support@smsindiahub.in")
PLATFORM_SUPPORT_PHONE = env("PLATFORM_SUPPORT_PHONE", default="+91 8305781001")
EMAIL_BACKEND = env(
    "EMAIL_BACKEND",
    default=(
        "django.core.mail.backends.smtp.EmailBackend"
        if EMAIL_HOST
        else "django.core.mail.backends.console.EmailBackend"
    ),
)

# Gateway / Provider Default Credentials (loaded from .env when not overridden per-tenant)
SMSINDIAHUB_API_KEY = env("SMSINDIAHUB_API_KEY", default="") or "mock_live_api_key_2026"
SMSINDIAHUB_SENDER_ID = env("SMSINDIAHUB_SENDER_ID", default="") or "SIHOTP"
SMSINDIAHUB_DLT_ENTITY_ID = env("SMSINDIAHUB_DLT_ENTITY_ID", default="") or "1401123456789012345"
SMSINDIAHUB_API_URL = (
    env("SMSINDIAHUB_API_URL", default="")
    or "https://cloud.smsindiahub.in/api/mt/SendSMS"
)
WHATSAPP_API_BASE_URL = (
    env("WHATSAPP_API_BASE_URL", default="")
    or "https://omni.smsindiahub.in/v23.0"
)
VOICE_API_URL = (
    env("VOICE_API_URL", default="")
    or "https://voice.smsindiahub.in/vb-api/v2/broadcasting"
)
SENDGRID_API_URL = (
    env("SENDGRID_API_URL", default="")
    or "https://api.sendgrid.com/v3/mail/send"
)
SENDGRID_API_KEY = env("SENDGRID_API_KEY", default="")
WHATSAPP_API_KEY = env("WHATSAPP_API_KEY", default="")
VOICE_API_KEY = env("VOICE_API_KEY", default="")

