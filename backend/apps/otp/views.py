from django.db import transaction
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.api_keys.authentication import ApiKeyAuthentication
from apps.api_keys.models import ApiKeyScope
from apps.api_keys.permissions import HasScope
from apps.delivery.fallback import ChannelFallbackService
from apps.otp.models import OtpPolicy, OtpRequest
from apps.otp.serializers import (
    OtpFallbackRequestSerializer,
    OtpPolicySerializer,
    OtpRequestDetailSerializer,
    OtpSendRequestSerializer,
    OtpSendResponseSerializer,
    OtpVerifyRequestSerializer,
)
from apps.otp.services import OtpService
from apps.wallet.views import BaseTenantView
from common.exceptions import (
    AuthenticationRequiredException,
    OtpRequestNotFoundException,
)


class OtpSendView(BaseTenantView):
    """
    POST /api/v1/otp/send/
    Creates a new OTP verification request, reserves wallet funds atomically,
    and initiates dispatch via the designated provider adapter.
    """

    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.OTP_SEND)]

    def post(self, request):
        tenant = self.get_tenant(request)
        application = getattr(request, "application", None)
        if not application:
            application = tenant.applications.first()
            if not application:
                raise AuthenticationRequiredException("No application found for this tenant account.")

        serializer = OtpSendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        chosen_channel = data.get("channel")
        if not chosen_channel:
            policy = OtpService.get_or_create_default_policy(tenant)
            chosen_channel = policy.primary_channel or "SMS"

        otp_request, raw_otp, is_duplicate = OtpService.create_and_dispatch_otp(
            tenant=tenant,
            application=application,
            recipient=data["recipient"],
            channel=chosen_channel,
            idempotency_key=data.get("idempotency_key", ""),
            reference_id=data.get("reference_id", ""),
            authorized_email=data.get("authorized_email", ""),
            template_id=data.get("template_id", ""),
            auto_fallback=data.get("auto_fallback", True),
        )

        response_serializer = OtpSendResponseSerializer(otp_request)
        return Response(
            {
                "status": "success",
                "data": response_serializer.data,
                "error": None,
            },
            status=status.HTTP_200_OK if is_duplicate else status.HTTP_201_CREATED,
        )


class OtpVerifyView(BaseTenantView):
    """
    POST /api/v1/otp/verify/
    Atomically verifies a submitted code against PostgreSQL authoritative state.
    Enforces expiry, lockouts, attempt counters, and single-use consumption.
    """

    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.OTP_VERIFY)]

    def post(self, request):
        tenant = self.get_tenant(request)
        serializer = OtpVerifyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = OtpService.verify_otp(
            tenant=tenant,
            request_id=str(data["request_id"]),
            candidate_code=data["code"],
        )

        return Response(
            {
                "status": "success",
                "data": result,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class OtpRequestListView(BaseTenantView):
    """
    GET /api/v1/otp/requests/
    Lists recent tenant-isolated OTP verification request IDs (with masked recipients)
    for Audit & Traceability lookup. Never exposes raw OTPs or secrets.
    """

    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request):
        tenant = self.get_tenant(request)
        try:
            limit = max(1, min(int(request.query_params.get("limit", 15)), 50))
        except (TypeError, ValueError):
            limit = 15

        qs = OtpRequest.objects.filter(tenant=tenant).order_by("-created_at")[:limit]
        results = []
        for req in qs:
            raw_rec = req.recipient or ""
            if len(raw_rec) > 6:
                masked_rec = raw_rec[:4] + "****" + raw_rec[-4:]
            else:
                masked_rec = "***"
            results.append(
                {
                    "request_id": str(req.id),
                    "channel": req.channel,
                    "status": req.status,
                    "recipient_masked": masked_rec,
                    "attempts_count": req.attempts_count,
                    "max_attempts": req.max_attempts,
                    "created_at": req.created_at.isoformat() if req.created_at else None,
                }
            )

        return Response(
            {
                "status": "success",
                "data": results,
                "error": None,
            }
        )


class OtpRequestDetailView(BaseTenantView):
    """
    GET /api/v1/otp/requests/{request_id}/
    Inspects tenant-isolated OTP request status, attempt counters, and delivery telemetry.
    """

    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request, request_id):
        tenant = self.get_tenant(request)
        try:
            otp_request = (
                OtpRequest.objects.prefetch_related("delivery_attempts")
                .get(id=request_id, tenant=tenant)
            )
        except (OtpRequest.DoesNotExist, ValueError):
            raise OtpRequestNotFoundException(f"No OTP request found for ID '{request_id}'.")

        serializer = OtpRequestDetailSerializer(otp_request)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )


class OtpFallbackView(BaseTenantView):
    """
    POST /api/v1/otp/fallback/
    Triggers policy-driven multi-channel fallback for an existing OTP request.
    Enforces zero-dual-active OTPs, immutable separate financial ledger tracking,
    and zero plaintext OTP exposure in HTTP responses.
    """

    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.OTP_SEND)]

    def post(self, request):
        tenant = self.get_tenant(request)
        serializer = OtpFallbackRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = ChannelFallbackService.trigger_fallback(
            tenant=tenant,
            request_id=str(data["request_id"]),
            target_channel=data.get("target_channel") or None,
            otp_action=data.get("otp_action") or None,
            custom_recipient=data.get("custom_recipient") or None,
            idempotency_key=data.get("idempotency_key", ""),
        )
        # Never expose plaintext raw OTP in HTTP responses
        safe_result = {k: v for k, v in result.items() if k != "raw_code"}

        return Response(
            {
                "status": "success",
                "data": safe_result,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class OtpPolicyView(BaseTenantView):
    """
    GET /api/v1/otp/policy/
    Retrieves the tenant's current active OTP policy, along with platform-enforced bounds.

    PUT / PATCH /api/v1/otp/policy/
    Updates configurable OTP policy settings.
    Atomically increments policy version and records an immutable audit log.
    """

    def get(self, request):
        tenant = self.get_tenant(request)
        policy = OtpService.get_or_create_default_policy(tenant)
        serializer = OtpPolicySerializer(policy)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "platform_bounds": {
                    "otp_length": [4, 6, 8],
                    "ttl_seconds": {"min": 30, "max": 900},
                    "max_attempts": {"min": 1, "max": 10},
                    "cooldown_seconds": {"min": 15, "max": 300},
                    "resend_limit": {"min": 1, "max": 5},
                    "max_recipient_requests_per_window": {"min": 1, "max": 20},
                    "max_daily_requests_per_recipient": {"min": 1, "max": 50},
                },
                "error": None,
            },
            status=status.HTTP_200_OK,
        )

    def put(self, request):
        return self._update_policy(request, partial=False)

    def patch(self, request):
        return self._update_policy(request, partial=True)

    def _update_policy(self, request, partial=False):
        tenant = self.get_tenant(request)
        policy = OtpService.get_or_create_default_policy(tenant)
        old_version = policy.version

        serializer = OtpPolicySerializer(policy, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            updated_policy = serializer.save()
            updated_policy.version = old_version + 1
            updated_policy.save(update_fields=["version", "updated_at"])

            # Create immutable audit log entry
            from apps.audit.models import AuditAction
            from apps.audit.services import AuditService

            AuditService.log_request_action(
                request,
                tenant=tenant,
                action=AuditAction.POLICY_UPDATED,
                resource_type="OtpPolicy",
                resource_id=str(updated_policy.id),
                details={
                    "summary": f"OTP policy updated to v{updated_policy.version}",
                    "description": f"OTP policy updated to v{updated_policy.version}",
                    "old_version": old_version,
                    "new_version": updated_policy.version,
                    "changed_fields": list(request.data.keys()),
                },
            )

        return Response(
            {
                "status": "success",
                "data": OtpPolicySerializer(updated_policy).data,
                "message": f"OTP policy updated successfully to version {updated_policy.version}.",
                "error": None,
            },
            status=status.HTTP_200_OK,
        )
