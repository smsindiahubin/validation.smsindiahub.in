import logging

from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.accounts.models import User, UserRole
from apps.accounts.serializers import AdminUserSerializer
from apps.api_keys.authentication import ApiKeyAuthentication, get_client_ip

logger = logging.getLogger(__name__)


class AdminManagementView(APIView):
    """
    Platform administrator view.
    Enforces the Two Original Root Admins rule:
    Only the two designated original root platform administrators (info@smsindiahub.in / director@smsindiahub.in)
    can provision new administrators.
    Newly created administrators cannot create additional admins or escalate privileges.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def check_admin_permission(self, request):
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)
        is_admin = False

        if user and user.is_authenticated and (getattr(user, "is_super_admin", False) or getattr(user, "is_staff", False)):
            is_admin = True
        elif api_key and getattr(api_key, "tenant", None) and api_key.tenant.tenant_type == "SUPER_ADMIN":
            is_admin = True

        if not is_admin:
            raise PermissionDenied("Only authenticated administrators can access the admin console.")

    def check_root_admin_permission(self, request):
        self.check_admin_permission(request)
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            api_key = getattr(request, "api_key", None)
            if api_key and getattr(api_key, "tenant", None) and api_key.tenant.tenant_type == "SUPER_ADMIN":
                return True
            raise PermissionDenied("Authenticated root administrator credentials are required to manage platform administrators.")

        if not getattr(user, "is_original_root_admin", False):
            raise PermissionDenied(
                "Access Denied: Only the two designated original root platform administrators can provision new administrators."
            )
        return True

    def get(self, request):
        self.check_admin_permission(request)
        admins = User.objects.filter(role=UserRole.SUPER_ADMIN).order_by("-last_login", "-date_joined")
        if str(request.query_params.get("active_only", "")).lower() in ("1", "true", "yes"):
            admins = admins.filter(is_active=True)
        serializer = AdminUserSerializer(admins, many=True)
        user = getattr(request, "user", None)
        can_create = bool(user and user.is_authenticated and getattr(user, "is_original_root_admin", False))
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "can_create_admin": can_create,
                "error": None,
            }
        )

    def post(self, request):
        self.check_root_admin_permission(request)
        serializer = AdminUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Audit log creation using authoritative AuditLog schema
        from apps.audit.models import AuditAction, AuditLog

        try:
            actor_email = (
                getattr(request.user, "email", None)
                or (request.tenant.contact_email if getattr(request, "tenant", None) else "")
                or "root@smsindiahub.in"
            )
            AuditLog.objects.create(
                tenant=getattr(user, "tenant", None),
                actor_email=actor_email,
                actor_role="SUPER_ADMIN",
                action=AuditAction.SECURITY_ALERT,
                resource_type="USER",
                resource_id=str(user.id),
                ip_address=get_client_ip(request),
                details={
                    "event": "ADMIN_CREATED_BY_ROOT",
                    "created_admin_email": user.email,
                    "created_admin_id": str(user.id),
                    "is_root_admin": False,
                },
            )
        except Exception:
            logger.exception("Failed writing AuditLog entry for ADMIN_CREATED_BY_ROOT on user %s", user.id)

        return Response(
            {
                "status": "success",
                "data": AdminUserSerializer(user).data,
                "message": f"Administrator '{user.email}' provisioned successfully by Original Root Admin.",
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )
