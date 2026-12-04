import logging
import uuid
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from common.webhook_security import verify_webhook_secret

logger = logging.getLogger(__name__)


class SmsIndiaHubCallbackView(APIView):
    """
    POST /api/v1/delivery/callbacks/smsindiahub/
    Idempotent, replay-safe webhook receiver for handset delivery reports (DLR).
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        verify_webhook_secret(request, specific_setting="DLR_WEBHOOK_SECRET")
        return self._handle_callback(request.data)

    def get(self, request):
        # Some legacy SMS gateways send DLR via GET query parameters
        verify_webhook_secret(request, specific_setting="DLR_WEBHOOK_SECRET")
        return self._handle_callback(request.query_params)

    def _handle_callback(self, params):
        job_id = params.get("job_id") or params.get("message_id") or params.get("custom")
        dlr_status = (params.get("status") or params.get("dlr_status") or "").upper()

        if not job_id:
            return Response(
                {"status": "error", "message": "Missing job_id or message correlation identifier."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Lookup DeliveryAttempt safely by provider_reference_id or valid UUID id
        attempt = DeliveryAttempt.objects.filter(provider_reference_id=str(job_id)).first()
        if not attempt:
            try:
                parsed_uuid = uuid.UUID(str(job_id))
                attempt = DeliveryAttempt.objects.filter(id=parsed_uuid).first()
            except (ValueError, TypeError):
                attempt = None

        if not attempt:
            logger.warning("Received DLR callback for unrecognized reference: %s", job_id)
            # Return 200 to prevent provider from indefinitely retrying unknown reference
            return Response(
                {"status": "ignored", "message": "Reference not found internally."},
                status=status.HTTP_200_OK,
            )

        # Idempotency guard: if already in a terminal delivery state, do not repeat mutation
        if attempt.status in (DeliveryStatus.DELIVERED, DeliveryStatus.DELIVERY_FAILED):
            logger.info("Idempotent DLR replay ignored for attempt %s", attempt.id)
            return Response(
                {"status": "success", "message": "DLR already processed."},
                status=status.HTTP_200_OK,
            )

        now = timezone.now()
        if "UNDELIV" in dlr_status or "FAIL" in dlr_status or "REJECT" in dlr_status or "EXPIRED" in dlr_status:
            attempt.status = DeliveryStatus.DELIVERY_FAILED
            attempt.error_code = dlr_status
            attempt.error_message = params.get("reason", "Carrier handset delivery failed.")
            logger.warning("Handset delivery failed for attempt %s: %s", attempt.id, dlr_status)
        elif "DELIV" in dlr_status or dlr_status == "SUCCESS":
            attempt.status = DeliveryStatus.DELIVERED
            attempt.delivered_at = now
            logger.info("Handset delivery confirmed for attempt %s (msg: %s)", attempt.id, job_id)

        attempt.save(update_fields=["status", "delivered_at", "error_code", "error_message", "updated_at"])

        # Auto-trigger next configured fallback channel if carrier DLR reports handset delivery failure
        auto_fallback_result = None
        if attempt.status == DeliveryStatus.DELIVERY_FAILED and attempt.otp_request_id:
            try:
                from apps.delivery.fallback import ChannelFallbackService
                from apps.otp.models import OtpPolicy, OtpStatus

                otp_req = attempt.otp_request
                if otp_req.status == OtpStatus.ACTIVE:
                    policy = OtpPolicy.objects.filter(tenant=otp_req.tenant, is_default=True).first()
                    if policy and policy.fallback_channels:
                        tried = {otp_req.channel} | set(otp_req.delivery_attempts.values_list("channel", flat=True))
                        auth_email = (otp_req.metadata or {}).get("authorized_email")
                        for fb_ch in policy.fallback_channels:
                            if fb_ch in tried:
                                continue
                            if fb_ch == "EMAIL" and "@" not in (otp_req.recipient or "") and not auth_email:
                                continue
                            if fb_ch in ("SMS", "WHATSAPP", "VOICE") and "@" in (otp_req.recipient or ""):
                                continue
                            fb_res = ChannelFallbackService.trigger_fallback(
                                tenant=otp_req.tenant,
                                request_id=str(otp_req.id),
                                target_channel=fb_ch,
                            )
                            auto_fallback_result = {
                                "fallback_channel": fb_res.get("fallback_channel"),
                                "outcome": fb_res.get("outcome"),
                            }
                            if fb_res.get("outcome") == "ACCEPTED":
                                break
            except Exception as exc:
                logger.warning("Auto-fallback after DLR failure skipped for attempt %s: %s", attempt.id, exc)

        return Response(
            {
                "status": "success",
                "message": "DLR recorded successfully.",
                "attempt_id": str(attempt.id),
                "attempt_status": attempt.status,
                **({"auto_fallback": auto_fallback_result} if auto_fallback_result else {}),
            },
            status=status.HTTP_200_OK,
        )
