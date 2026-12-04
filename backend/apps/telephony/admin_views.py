from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.accounts.models import UserRole
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.telephony.models import MissedCallNumber
from apps.telephony.serializers import MissedCallNumberSerializer
from apps.tenants.models import Tenant


class AdminTelephonyPermissionMixin:
    """Restricts access strictly to authenticated platform administrators."""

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
            raise PermissionDenied("Only authenticated administrators can manage telephony inventory.")


class AdminNumberManagementView(APIView, AdminTelephonyPermissionMixin):
    """
    Admin Telephony Inventory API.
    Lists and registers provider verification numbers.
    """

    def get(self, request):
        self.check_admin_permission(request)
        assigned_only = request.query_params.get("assigned_only", "").lower() in ("true", "1", "yes")
        numbers = MissedCallNumber.objects.all()
        if assigned_only:
            numbers = numbers.filter(assigned_tenant__isnull=False)
        numbers = numbers.order_by("-assigned_at", "-created_at")
        serializer = MissedCallNumberSerializer(numbers, many=True)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "total_count": numbers.count(),
                "error": None,
            }
        )

    def post(self, request):
        self.check_admin_permission(request)
        phone = request.data.get("phone_number", "").strip().replace(" ", "").replace("-", "")
        if not phone or len(phone.replace("+", "")) < 8:
            raise ValidationError({"phone_number": "A valid international phone number is required."})

        if MissedCallNumber.objects.filter(phone_number=phone).exists():
            raise ValidationError({"phone_number": f"Number {phone} is already registered in inventory."})

        provider = request.data.get("provider_name", "SMSINDIAHUB").strip() or "SMSINDIAHUB"
        tenant_id = request.data.get("assigned_tenant")
        assigned_tenant = None
        if tenant_id:
            try:
                assigned_tenant = Tenant.objects.get(id=tenant_id)
            except (Tenant.DoesNotExist, ValueError):
                raise ValidationError({"assigned_tenant": "Specified customer tenant does not exist."})

        num = MissedCallNumber.objects.create(
            phone_number=phone,
            provider_name=provider,
            is_active=request.data.get("is_active", True),
            assigned_tenant=assigned_tenant,
            assigned_at=timezone.now() if assigned_tenant else None,
            assignment_notes=request.data.get("assignment_notes", "").strip(),
        )
        if assigned_tenant:
            MissedCallNumber.objects.filter(assigned_tenant=assigned_tenant).exclude(id=num.id).update(
                assigned_tenant=None,
                assigned_at=None,
            )
            assigned_tenant.assigned_missed_call_number = num.phone_number
            assigned_tenant.save(update_fields=["assigned_missed_call_number", "updated_at"])

        return Response(
            {
                "status": "success",
                "data": MissedCallNumberSerializer(num).data,
                "message": f"Verification number {num.phone_number} registered successfully.",
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class AdminNumberAssignView(APIView, AdminTelephonyPermissionMixin):
    """
    Assigns or unassigns a verification number to a customer organization.
    Ensures dedicated 1:1 customer assignment and syncs Tenant.assigned_missed_call_number.
    """

    def post(self, request, number_id):
        self.check_admin_permission(request)
        try:
            num = MissedCallNumber.objects.get(id=number_id)
        except MissedCallNumber.DoesNotExist:
            raise NotFound("Verification number not found.")

        old_tenant = num.assigned_tenant
        tenant_id = request.data.get("tenant_id")
        if not tenant_id:
            # Unassign number and clear tenant mirror field
            num.assigned_tenant = None
            num.assigned_at = None
            num.save(update_fields=["assigned_tenant", "assigned_at", "updated_at"])
            if old_tenant and old_tenant.assigned_missed_call_number == num.phone_number:
                old_tenant.assigned_missed_call_number = ""
                old_tenant.save(update_fields=["assigned_missed_call_number", "updated_at"])
            return Response(
                {
                    "status": "success",
                    "data": MissedCallNumberSerializer(num).data,
                    "message": f"Number {num.phone_number} unassigned from {old_tenant.name if old_tenant else 'customer'}.",
                }
            )

        try:
            target_tenant = Tenant.objects.get(id=tenant_id)
        except (Tenant.DoesNotExist, ValueError):
            raise ValidationError({"tenant_id": "Specified customer does not exist."})

        if old_tenant and old_tenant.id != target_tenant.id and old_tenant.assigned_missed_call_number == num.phone_number:
            old_tenant.assigned_missed_call_number = ""
            old_tenant.save(update_fields=["assigned_missed_call_number", "updated_at"])

        # Release any existing DID assigned to target_tenant
        existing = MissedCallNumber.objects.filter(assigned_tenant=target_tenant).exclude(id=num.id)
        if existing.exists():
            existing.update(assigned_tenant=None, assigned_at=None)

        num.assigned_tenant = target_tenant
        num.assigned_at = timezone.now()
        num.save(update_fields=["assigned_tenant", "assigned_at", "updated_at"])

        target_tenant.assigned_missed_call_number = num.phone_number
        target_tenant.save(update_fields=["assigned_missed_call_number", "updated_at"])

        return Response(
            {
                "status": "success",
                "data": MissedCallNumberSerializer(num).data,
                "message": f"Number {num.phone_number} successfully assigned to customer '{target_tenant.name}'.",
                "error": None,
            }
        )


class AdminNumberStatusView(APIView, AdminTelephonyPermissionMixin):
    """Toggles active/inactive status of a verification number."""

    def post(self, request, number_id):
        self.check_admin_permission(request)
        try:
            num = MissedCallNumber.objects.get(id=number_id)
        except MissedCallNumber.DoesNotExist:
            raise NotFound("Verification number not found.")

        is_active = request.data.get("is_active")
        if is_active is None:
            num.is_active = not num.is_active
        else:
            num.is_active = bool(is_active)

        num.save(update_fields=["is_active", "updated_at"])
        status_text = "Active" if num.is_active else "Inactive"
        return Response(
            {
                "status": "success",
                "data": MissedCallNumberSerializer(num).data,
                "message": f"Number {num.phone_number} is now {status_text}.",
                "error": None,
            }
        )
