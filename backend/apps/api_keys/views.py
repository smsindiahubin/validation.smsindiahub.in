from datetime import timedelta
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.api_keys.models import ApiKey, ApiKeyAction, ApiKeyHistory, TenantIpRule
from apps.api_keys.serializers import (
    ApiKeyCreateSerializer,
    ApiKeyHistorySerializer,
    ApiKeySerializer,
    TenantIpRuleSerializer,
)
from apps.applications.models import Application
from common.exceptions import AuthenticationRequiredException


def resolve_tenant(request, allow_superadmin_all: bool = False):
    """
    Resolves the authenticated tenant strictly from server-side context.
    NEVER trusts client-supplied tenant ID for non-super-admin accounts.
    """
    tenant = getattr(request, "tenant", None)
    if tenant:
        return tenant
    if request.user and request.user.is_authenticated:
        if getattr(request.user, "tenant", None):
            return request.user.tenant
        if getattr(request.user, "is_super_admin", False):
            tenant_id = request.query_params.get("tenant_id")
            if tenant_id:
                from apps.tenants.models import Tenant
                t = Tenant.objects.filter(pk=tenant_id).first()
                if t:
                    return t
                raise NotFound("Specified customer tenant was not found.")
            if allow_superadmin_all:
                return None
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"tenant_id": "Super Admin must specify a customer tenant_id for this tenant-scoped operation."})
    raise AuthenticationRequiredException("Could not resolve authenticated tenant identity.")


class ApiKeyListCreateView(APIView):
    """
    API endpoint for listing and generating tenant-scoped API keys.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        tenant = resolve_tenant(request)
        keys = ApiKey.objects.filter(tenant=tenant).order_by("-created_at")
        serializer = ApiKeySerializer(keys, many=True)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )

    def post(self, request):
        tenant = resolve_tenant(request)
        serializer = ApiKeyCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Retrieve or auto-create the tenant's single MVP application
        application, _ = Application.objects.get_or_create(
            tenant=tenant,
            defaults={
                "name": f"{tenant.name} App",
                "app_id": f"app_{tenant.slug[:16]}",
            },
        )

        user = getattr(request, "user", None)
        actor_email = user.email if (user and user.is_authenticated) else ""
        actor_name = (
            f"{user.first_name} {user.last_name}".strip()
            if (user and user.is_authenticated)
            else ""
        )

        instance, raw_key = ApiKey.generate(
            tenant=tenant,
            application=application,
            name=serializer.validated_data.get("name"),
            environment=serializer.validated_data.get("environment"),
            scopes=serializer.validated_data.get("scopes"),
            expires_at=serializer.validated_data.get("expires_at"),
            actor_email=actor_email,
            actor_name=actor_name,
            action=ApiKeyAction.CREATED,
            notes="API key created from dashboard",
        )

        response_data = ApiKeySerializer(instance).data
        response_data["secret_key"] = raw_key  # ONLY displayed once at creation!

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.API_KEY_CREATED,
            resource_type="API_KEY",
            resource_id=str(instance.id),
            details={
                "summary": f"Created {instance.environment} API key '{instance.name}' ({instance.prefix}...)",
                "key_prefix": instance.prefix,
                "environment": instance.environment,
            },
        )

        return Response(
            {
                "status": "success",
                "data": response_data,
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class ApiKeyRegenerateView(APIView):
    """
    POST /api/v1/api-keys/regenerate/
    POST /api/v1/api-keys/<uuid:key_id>/regenerate/
    Atomically revokes the existing key (or latest active key) and issues a fresh live key
    with an updated 1-year renewal date, recording the REGENERATED event in ApiKeyHistory.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, key_id=None):
        tenant = resolve_tenant(request)
        old_key = None
        if key_id:
            old_key = ApiKey.objects.filter(id=key_id, tenant=tenant).first()
            if not old_key:
                raise NotFound("API key not found or not owned by this tenant.")
        else:
            old_key = ApiKey.objects.filter(tenant=tenant, is_active=True).order_by("-created_at").first()

        application, _ = Application.objects.get_or_create(
            tenant=tenant,
            defaults={
                "name": f"{tenant.name} App",
                "app_id": f"app_{tenant.slug[:16]}",
            },
        )

        user = getattr(request, "user", None)
        actor_email = user.email if (user and user.is_authenticated) else ""
        actor_name = (
            f"{user.first_name} {user.last_name}".strip()
            if (user and user.is_authenticated)
            else ""
        )

        key_name = request.data.get("name") or (old_key.name if old_key else "Primary API Key")
        env = old_key.environment if old_key else "LIVE"
        scopes = old_key.scopes if old_key else None
        old_prefix = old_key.prefix if old_key else "none"

        if old_key and old_key.is_active:
            old_key.revoke(
                actor_email=actor_email,
                actor_name=actor_name,
                notes=f"Revoked during regeneration of '{key_name}'",
                log_history=False,
            )

        renewal_dt = None
        if tenant.account_renewal_date:
            import datetime as dt
            renewal_dt = timezone.make_aware(dt.datetime.combine(tenant.account_renewal_date, dt.time(23, 59, 59)))
        else:
            base_time = getattr(tenant, "created_at", None) or timezone.now()
            renewal_dt = base_time + timedelta(days=365)

        new_key, raw_key = ApiKey.generate(
            tenant=tenant,
            application=application,
            name=key_name,
            environment=env,
            scopes=scopes,
            expires_at=renewal_dt,
            actor_email=actor_email,
            actor_name=actor_name,
            action=ApiKeyAction.REGENERATED,
            notes=f"Regenerated from previous key {old_prefix}",
        )

        response_data = ApiKeySerializer(new_key).data
        response_data["secret_key"] = raw_key

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.API_KEY_CREATED,
            resource_type="API_KEY",
            resource_id=str(new_key.id),
            details={
                "summary": f"Regenerated API key '{new_key.name}' (new prefix {new_key.prefix}..., replaced {old_prefix})",
                "event": "API_KEY_REGENERATED",
                "new_prefix": new_key.prefix,
                "old_prefix": old_prefix,
            },
        )
        return Response(
            {
                "status": "success",
                "message": "New API key regenerated successfully. Save your secret key now.",
                "data": response_data,
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class ApiKeyRevokeView(APIView):
    """
    API endpoint to immediately revoke an API key.
    Strictly tenant-scoped to prevent IDOR / cross-tenant revocation.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, key_id):
        tenant = resolve_tenant(request)
        try:
            api_key = ApiKey.objects.get(id=key_id, tenant=tenant)
        except ApiKey.DoesNotExist:
            raise NotFound("API key not found or not owned by this tenant.")

        user = getattr(request, "user", None)
        actor_email = getattr(user, "email", "") or ""
        first_name = getattr(user, "first_name", "") or ""
        last_name = getattr(user, "last_name", "") or ""
        actor_name = f"{first_name} {last_name}".strip() or actor_email

        api_key.revoke(
            actor_email=actor_email,
            actor_name=actor_name,
            notes="API key revoked from dashboard",
        )
        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.API_KEY_REVOKED,
            resource_type="API_KEY",
            resource_id=str(api_key.id),
            details={
                "summary": f"Revoked API key '{api_key.name}' ({api_key.prefix}...)",
                "key_prefix": api_key.prefix,
            },
        )
        return Response(
            {
                "status": "success",
                "data": {"message": f"API key {api_key.prefix}... has been revoked successfully."},
                "error": None,
            }
        )


class TenantIpRuleListCreateView(APIView):
    """
    API endpoint to manage IP allowlist rules for a tenant.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        tenant = resolve_tenant(request)
        rules = TenantIpRule.objects.filter(tenant=tenant).order_by("-created_at")
        serializer = TenantIpRuleSerializer(rules, many=True)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )

    def post(self, request):
        tenant = resolve_tenant(request)
        serializer = TenantIpRuleSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ip_val = serializer.validated_data.get("ip_address")
        if TenantIpRule.objects.filter(tenant=tenant, ip_address=ip_val).exists():
            raise ValidationError({"ip_address": f"IP address '{ip_val}' is already in the allowlist."})
        try:
            rule = serializer.save(tenant=tenant)
        except IntegrityError:
            raise ValidationError({"ip_address": f"IP address '{ip_val}' is already in the allowlist."})
        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.SECURITY_ALERT,
            resource_type="IP_ALLOWLIST",
            resource_id=str(rule.id),
            details={
                "summary": f"Added IP allowlist rule '{rule.ip_address}' ({getattr(rule, 'description', '') or 'Allowlist rule'})",
                "event": "IP_RULE_ADDED",
                "ip_rule": rule.ip_address,
            },
        )
        return Response(
            {
                "status": "success",
                "data": TenantIpRuleSerializer(rule).data,
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class TenantIpRuleDetailView(APIView):
    """
    DELETE /api/v1/api-keys/ip-rules/<uuid:rule_id>/
    Deletes or disables an IP allowlist rule owned by the authenticated tenant.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, rule_id):
        tenant = resolve_tenant(request)
        rule = TenantIpRule.objects.filter(id=rule_id, tenant=tenant).first()
        if not rule:
            raise NotFound("IP allowlist rule not found or not owned by this tenant.")
        ip_addr = rule.ip_address
        rule_id_str = str(rule.id)
        rule.delete()
        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.SECURITY_ALERT,
            resource_type="IP_ALLOWLIST",
            resource_id=rule_id_str,
            details={
                "summary": f"Removed IP allowlist rule '{ip_addr}'",
                "event": "IP_RULE_REMOVED",
                "ip_rule": ip_addr,
            },
        )
        return Response(
            {
                "status": "success",
                "data": {"message": f"IP rule '{ip_addr}' removed."},
                "error": None,
            }
        )
