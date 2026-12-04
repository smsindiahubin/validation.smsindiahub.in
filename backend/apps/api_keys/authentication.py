from django.utils import timezone
from rest_framework.authentication import BaseAuthentication

from apps.api_keys.models import ApiKey, TenantIpRule
from common.exceptions import (
    AccountInactiveException,
    AccountSuspendedException,
    ApiKeyExpiredException,
    ApiKeyRevokedException,
    InvalidApiKeyException,
    IpNotAllowlistedException,
)


class ApiKeyPrincipal:
    """
    Principal object representing an authenticated machine / API Key identity.
    Adheres to Django User protocol so DRF's IsAuthenticated passes.
    """

    is_authenticated = True
    is_anonymous = False
    is_active = True
    is_staff = False
    is_superuser = False

    def __init__(self, tenant, api_key):
        self.tenant = tenant
        self.api_key = api_key

    def __str__(self):
        return f"ApiKeyPrincipal({self.api_key.prefix} for {self.tenant.name})"

    @property
    def is_super_admin(self) -> bool:
        return False

    @property
    def is_reseller(self) -> bool:
        return self.tenant.is_reseller

    @property
    def is_customer(self) -> bool:
        return self.tenant.is_customer


def _is_trusted_proxy(remote_addr: str, trusted_entries: set) -> bool:
    if not remote_addr:
        return False
    if remote_addr in trusted_entries:
        return True
    import ipaddress

    try:
        peer_ip = ipaddress.ip_address(remote_addr)
    except ValueError:
        return False
    for entry in trusted_entries:
        if "/" not in entry:
            continue
        try:
            if peer_ip in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            continue
    return False


def get_client_ip(request):
    """
    Extracts client IP safely.
    Only trusts X-Forwarded-For when the direct peer (REMOTE_ADDR) matches
    settings.TRUSTED_PROXY_IPS (exact IP or CIDR subnet), preventing IP-spoofing bypasses.
    """
    from django.conf import settings

    remote_addr = (request.META.get("REMOTE_ADDR") or "").strip()
    trusted_proxies = {
        str(ip).strip()
        for ip in getattr(settings, "TRUSTED_PROXY_IPS", ["127.0.0.1", "::1"])
        if str(ip).strip()
    }
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for and _is_trusted_proxy(remote_addr, trusted_proxies):
        forwarded_ips = [part.strip() for part in x_forwarded_for.split(",") if part.strip()]
        if forwarded_ips:
            return forwarded_ips[0]
    return remote_addr


class ApiKeyAuthentication(BaseAuthentication):
    """
    Authenticates requests via the X-API-Key header or Authorization Bearer token.
    Attaches `request.tenant`, `request.api_key`, and `request.application`.
    """

    def authenticate(self, request):
        auth_header = request.headers.get("X-API-Key") or request.headers.get("Authorization")
        if not auth_header:
            return None  # Fall through to other auth backends if not provided

        if auth_header.startswith("Bearer "):
            raw_key = auth_header[7:].strip()
        else:
            raw_key = auth_header.strip()

        # Key structure: val_{env}_{token}_{secret}
        # The prefix is everything up to the underscore before the secret
        parts = raw_key.rsplit("_", 1)
        if len(parts) != 2:
            raise InvalidApiKeyException()

        prefix = parts[0]

        try:
            api_key = ApiKey.objects.select_related("tenant", "application").get(prefix=prefix)
        except ApiKey.DoesNotExist:
            raise InvalidApiKeyException()

        # Verify key cryptographic hash
        if not api_key.verify_secret(raw_key):
            raise InvalidApiKeyException()

        # Check key revocation & active state
        if not api_key.is_active or api_key.revoked_at is not None:
            raise ApiKeyRevokedException()

        # Check expiry
        if api_key.is_expired:
            raise ApiKeyExpiredException()

        tenant = api_key.tenant

        # Enforce tenant-level renewal expiry alongside key-level expiry
        if tenant.account_renewal_date and timezone.localdate() > tenant.account_renewal_date:
            raise ApiKeyExpiredException("Tenant account renewal date has expired.")

        # Check tenant lifecycle status
        if not tenant.is_active:
            raise AccountInactiveException()

        if tenant.is_suspended:
            raise AccountSuspendedException()

        # Check IP allowlist if tenant has active rules
        active_ip_rules = TenantIpRule.objects.filter(tenant=tenant, is_active=True)
        if active_ip_rules.exists():
            client_ip = get_client_ip(request)
            if not active_ip_rules.filter(ip_address=client_ip).exists():
                raise IpNotAllowlistedException()

        # Attach tenant context to request
        request.tenant = tenant
        request.api_key = api_key
        request.application = api_key.application

        # Update last_used_at timestamp asynchronously/safely
        ApiKey.objects.filter(id=api_key.id).update(last_used_at=timezone.now())

        principal = ApiKeyPrincipal(tenant=tenant, api_key=api_key)
        return (principal, api_key)
