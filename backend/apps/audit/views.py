import hmac

from django.conf import settings
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.api_keys.views import resolve_tenant
from apps.audit.models import AuditLog
from apps.audit.services import RetentionPolicyService, SupportTraceabilityService


class AuditLogListView(APIView):
    """
    List audit logs for the authenticated tenant or platform.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        tenant = resolve_tenant(request, allow_superadmin_all=True)
        qs = AuditLog.objects.select_related("tenant").all()
        if tenant:
            qs = qs.filter(tenant=tenant)
        elif not (request.user and request.user.is_authenticated and getattr(request.user, "is_super_admin", False)):
            raise PermissionDenied("Authentication required to view audit logs.")

        action_filter = (request.query_params.get("action") or "").strip().upper()
        if action_filter and action_filter != "ALL":
            qs = qs.filter(action=action_filter)

        try:
            limit = max(1, min(int(request.query_params.get("limit", 100)), 500))
        except (TypeError, ValueError):
            raise ValidationError({"limit": "limit must be a valid positive integer."})
        logs = qs[:limit]

        data = [
            {
                "id": str(log.id),
                "actor_email": log.actor_email,
                "actor_role": log.actor_role,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "tenant_name": log.tenant.company_name if log.tenant else "Platform",
                "ip_address": log.ip_address,
                "details": log.details,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
        ]

        return Response(
            {
                "status": "success",
                "data": data,
                "count": len(data),
                "error": None,
            }
        )


class SupportTraceView(APIView):
    """
    Provides safe support traceability for an OTP request.
    Redacts raw OTPs, HMAC digests, and provider credentials.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, request_id):
        tenant = resolve_tenant(request, allow_superadmin_all=True)
        result = SupportTraceabilityService.trace_request(str(request_id), tenant=tenant)
        if not result.get("found"):
            return Response(
                {
                    "status": "error",
                    "error": {
                        "code": "REQUEST_NOT_FOUND",
                        "message": result.get("error", "Request not found."),
                    },
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "status": "success",
                "data": result,
                "error": None,
            }
        )


class RetentionPurgeView(APIView):
    """
    Administrative trigger to purge operational logs older than 90 days.
    Restricted strictly to authenticated Super Admins (or valid server-configured AUDIT_PURGE_SECRET).
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)
        is_super_admin = bool(
            (user and user.is_authenticated and getattr(user, "is_super_admin", False))
            or (api_key and getattr(api_key, "tenant", None) and api_key.tenant.tenant_type == "SUPER_ADMIN")
        )
        if not is_super_admin:
            configured_secret = str(getattr(settings, "AUDIT_PURGE_SECRET", "") or "").strip()
            provided_secret = str(request.headers.get("X-SuperAdmin-Secret", "") or "").strip()
            if not (configured_secret and provided_secret and hmac.compare_digest(provided_secret, configured_secret)):
                raise PermissionDenied("Super admin authorization required for retention operations.")

        try:
            retention_days = int(request.data.get("retention_days", 90))
        except (TypeError, ValueError):
            raise ValidationError({"retention_days": "retention_days must be a valid integer."})
        if retention_days < 1 or retention_days > 3650:
            raise ValidationError({"retention_days": "retention_days must be between 1 and 3650."})

        result = RetentionPolicyService.purge_expired_operational_logs(retention_days=retention_days)

        return Response(
            {
                "status": "success",
                "data": result,
                "error": None,
            }
        )
