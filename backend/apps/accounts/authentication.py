from urllib.parse import urlparse
from django.conf import settings
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import PermissionDenied


class CsrfExemptSessionAuthentication(SessionAuthentication):
    """
    SessionAuthentication subclass for Next.js SPA proxied JSON APIs.
    Validates Origin / Referer on unsafe HTTP methods whenever a browser sends cross-origin
    headers, blocking third-party CSRF attacks while keeping same-origin proxied SPA fetches
    and headless API clients working seamlessly.
    """

    SAFE_METHODS = ("GET", "HEAD", "OPTIONS", "TRACE")

    def enforce_csrf(self, request):
        if request.method in self.SAFE_METHODS:
            return

        origin = (request.META.get("HTTP_ORIGIN") or "").strip()
        referer = (request.META.get("HTTP_REFERER") or "").strip()
        source_url = origin or referer
        if not source_url:
            return

        parsed = urlparse(source_url)
        source_origin = f"{parsed.scheme}://{parsed.netloc}".lower() if parsed.scheme and parsed.netloc else ""
        source_host = (parsed.hostname or "").lower()

        allowed_origins = {o.strip().lower() for o in getattr(settings, "CORS_ALLOWED_ORIGINS", [])}
        allowed_hosts = {h.strip().lower() for h in getattr(settings, "ALLOWED_HOSTS", []) if h != "*"}
        try:
            current_host = request.get_host().split(":")[0].lower()
            allowed_hosts.add(current_host)
        except Exception:
            pass

        if source_origin in allowed_origins or (source_host and source_host in allowed_hosts):
            return

        raise PermissionDenied("CSRF verification failed: cross-origin request rejected.")
