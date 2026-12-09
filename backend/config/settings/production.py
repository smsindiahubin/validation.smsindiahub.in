from django.core.exceptions import ImproperlyConfigured
from .base import *

DEBUG = False

# Reverse proxy TLS termination awareness (prevents redirect loops behind Nginx/Hostinger)
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

# Security headers for production
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# Fail closed if insecure dev defaults remain active in production
if not SECRET_KEY or "insecure-dev-key" in SECRET_KEY:
    raise ImproperlyConfigured("CRITICAL: Production requires a strong unique DJANGO_SECRET_KEY.")

if not OTP_SECRET_PEPPER or "insecure-dev-pepper" in OTP_SECRET_PEPPER:
    raise ImproperlyConfigured("CRITICAL: Production requires a strong unique OTP_SECRET_PEPPER.")

# Production Envelope Encryption Key Enforcement
OTP_ENCRYPTION_KEY = env("OTP_ENCRYPTION_KEY", default=None)
if not OTP_ENCRYPTION_KEY or OTP_ENCRYPTION_KEY == "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef":
    raise ImproperlyConfigured("CRITICAL: Production requires a unique non-default OTP_ENCRYPTION_KEY (64 hex chars).")

WEBHOOK_REQUIRE_SECRET = env.bool("WEBHOOK_REQUIRE_SECRET", default=True)

# Persistent PostgreSQL connection pooling with pre-use health checks for Gunicorn workers
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

