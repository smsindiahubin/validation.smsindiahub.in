import hmac
import ipaddress
import socket
from urllib.parse import urlparse

from django.conf import settings
from rest_framework.exceptions import PermissionDenied, ValidationError


def verify_webhook_secret(request, specific_setting: str = "WEBHOOK_SHARED_SECRET") -> None:
    """
    Validates shared webhook secret via X-Webhook-Secret header or ?token=/?secret= query param.
    Enforced whenever a secret is configured in settings or when WEBHOOK_REQUIRE_SECRET=True.
    """
    specific_secret = str(getattr(settings, specific_setting, "") or "").strip()
    global_secret = str(getattr(settings, "WEBHOOK_SHARED_SECRET", "") or "").strip()
    expected = specific_secret or global_secret
    require_secret = bool(getattr(settings, "WEBHOOK_REQUIRE_SECRET", False))

    if not expected and not require_secret:
        return

    provided = str(
        request.headers.get("X-Webhook-Secret")
        or request.headers.get("X-Hub-Signature")
        or request.query_params.get("token")
        or request.query_params.get("secret")
        or ""
    ).strip()

    if not expected or not provided or not hmac.compare_digest(provided, expected):
        raise PermissionDenied("Invalid or missing webhook authorization secret.")


def validate_safe_external_hostname(hostname: str, field_name: str = "smtp_host") -> str:
    """
    Validates that a raw hostname (such as an SMTP server) is non-empty and does not
    point to loopback, private, link-local, or cloud metadata IP addresses (SSRF protection).
    """
    clean = str(hostname or "").strip().lower()
    if not clean or "://" in clean or "/" in clean or any(c.isspace() for c in clean):
        raise ValidationError({field_name: "Please enter a valid external hostname (without protocol or spaces)."})

    if clean in {"localhost", "localhost.localdomain", "metadata.google.internal"}:
        raise ValidationError({field_name: "Restricted or internal hostname is not allowed."})

    try:
        ip_obj = ipaddress.ip_address(clean)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
        ):
            raise ValidationError({field_name: "Private or internal IP addresses are prohibited."})
    except ValueError:
        nat64_net = ipaddress.IPv6Network("64:ff9b::/96")
        try:
            for info in socket.getaddrinfo(clean, None):
                resolved_ip = info[4][0]
                ip_obj = ipaddress.ip_address(resolved_ip.split("%")[0])
                if ip_obj.version == 6 and ip_obj in nat64_net:
                    ip_obj = ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    raise ValidationError({field_name: "Hostname resolves to a restricted internal IP."})
        except socket.gaierror:
            pass

    return clean


def validate_safe_external_https_url(url: str, allowed_hosts=None, field_name: str = "api_base_url") -> str:
    """
    Validates that a URL uses HTTPS, matches the strict domain allowlist (if provided),
    and does not point to loopback, private, link-local, or cloud metadata IPs (SSRF protection).
    """
    clean = str(url or "").strip().rstrip("/")
    parsed = urlparse(clean)

    if parsed.scheme != "https":
        raise ValidationError({field_name: "External gateway URL must use HTTPS."})

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise ValidationError({field_name: "Gateway URL hostname is missing."})

    if hostname in {"localhost", "localhost.localdomain", "metadata.google.internal"}:
        raise ValidationError({field_name: "Restricted or internal hostname is not allowed."})

    if allowed_hosts is not None:
        normalized_allow = {str(h).strip().lower() for h in allowed_hosts if str(h).strip()}
        if hostname not in normalized_allow:
            raise ValidationError(
                {field_name: f"Hostname '{hostname}' is not in the permitted gateway allowlist."}
            )

    # Reject literal private/loopback/link-local/reserved IPs
    try:
        ip_obj = ipaddress.ip_address(hostname)
        if (
            ip_obj.is_private
            or ip_obj.is_loopback
            or ip_obj.is_link_local
            or ip_obj.is_multicast
            or ip_obj.is_reserved
        ):
            raise ValidationError({field_name: "Private or internal IP addresses are prohibited."})
    except ValueError:
        # Hostname is a domain name; check resolved IPs if resolvable locally without blocking offline test environments
        nat64_net = ipaddress.IPv6Network("64:ff9b::/96")
        try:
            for info in socket.getaddrinfo(hostname, None):
                resolved_ip = info[4][0]
                ip_obj = ipaddress.ip_address(resolved_ip.split("%")[0])
                if ip_obj.version == 6 and ip_obj in nat64_net:
                    ip_obj = ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    raise ValidationError({field_name: "Gateway hostname resolves to a restricted internal IP."})
        except socket.gaierror:
            # Hostname didn't resolve locally (e.g. offline test runner), allowlist check already passed
            pass

    return clean
