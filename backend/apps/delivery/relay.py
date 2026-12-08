import base64
import logging
from typing import List, Optional

from django.db import connection, transaction
from django.utils import timezone

from apps.delivery.models import DeliveryAttempt, DeliveryStatus, OutboxEvent, OutboxStatus
from apps.otp.crypto import decrypt_otp_code, encrypt_otp_code
from apps.otp.models import OtpRequest, OtpStatus
from apps.providers.adapters.base import ProviderOutcome
from apps.providers.adapters.mock_sms import MockSmsProviderAdapter
from apps.wallet.services import WalletService

logger = logging.getLogger(__name__)


class OutboxRelay:
    """
    Transactional Outbox Relay service.
    Guarantees at-least-once dispatch processing:
    1. Atomically claims batches of PENDING outbox events using SKIP LOCKED.
    2. Submits messages via configured provider adapters outside the DB transaction.
    3. Captures/releases wallet reservations and marks event COMPLETED or DEAD_LETTER.
    """

    @classmethod
    def create_outbox_event(
        cls,
        otp_request: OtpRequest,
        raw_otp: str,
        estimated_charge_paise: int,
    ) -> OutboxEvent:
        """
        Creates an OutboxEvent. MUST be called inside the same transaction
        that creates the OtpRequest and reserves wallet funds.
        """
        # Encrypt the raw OTP code using AES-256-GCM with AAD binding (tenant_id, otp_request.id)
        encrypted_bytes = encrypt_otp_code(
            raw_otp=raw_otp,
            tenant_id=str(otp_request.tenant_id),
            request_id=str(otp_request.id),
        )
        b64_encrypted = base64.b64encode(encrypted_bytes).decode("ascii")

        payload = {
            "otp_request_id": str(otp_request.id),
            "tenant_id": str(otp_request.tenant_id),
            "recipient": otp_request.recipient,
            "channel": otp_request.channel,
            "encrypted_otp": b64_encrypted,
            "ttl_seconds": otp_request.ttl_seconds,
            "estimated_charge_paise": estimated_charge_paise,
        }
        return OutboxEvent.objects.create(
            event_type="OTP_DISPATCH",
            aggregate_type="OtpRequest",
            aggregate_id=str(otp_request.id),
            payload=payload,
            status=OutboxStatus.PENDING,
        )

    @classmethod
    def claim_batch(cls, batch_size: int = 50) -> List[OutboxEvent]:
        """
        Atomically claims a batch of pending events.
        Uses skip_locked=True on PostgreSQL to prevent worker contention.
        """
        now = timezone.now()
        with transaction.atomic():
            qs = OutboxEvent.objects.filter(status=OutboxStatus.PENDING).order_by("created_at")
            if connection.vendor == "postgresql":
                claimed = list(qs.select_for_update(skip_locked=True)[:batch_size])
            else:
                claimed = list(qs.select_for_update()[:batch_size])

            if claimed:
                event_ids = [e.id for e in claimed]
                OutboxEvent.objects.filter(id__in=event_ids).update(
                    status=OutboxStatus.PROCESSING,
                    claimed_at=now,
                )
                for e in claimed:
                    e.status = OutboxStatus.PROCESSING
                    e.claimed_at = now
            return claimed

    @classmethod
    def process_event(
        cls,
        event: OutboxEvent,
        provider_adapter=None,
    ) -> bool:
        """
        Processes a single claimed outbox event.
        Guarantees idempotent provider execution and atomic billing resolution.
        """
        # Idempotency check: if event is already completed, return immediately
        if event.status == OutboxStatus.COMPLETED:
            logger.info("OutboxEvent %s is already in COMPLETED status", event.id)
            return True

        payload = event.payload
        otp_request_id = payload["otp_request_id"]
        recipient = payload["recipient"]
        channel = payload["channel"]
        ttl_seconds = payload.get("ttl_seconds", 300)
        estimated_charge = payload["estimated_charge_paise"]

        try:
            otp_request = OtpRequest.objects.select_related("tenant").get(id=otp_request_id)
        except OtpRequest.DoesNotExist:
            logger.error("OutboxEvent %s references non-existent OtpRequest %s", event.id, otp_request_id)
            event.status = OutboxStatus.DEAD_LETTER
            event.error_message = f"OtpRequest {otp_request_id} does not exist"
            event.payload["encrypted_otp"] = None
            if "raw_otp" in event.payload:
                event.payload["raw_otp"] = None
            event.save(update_fields=["status", "error_message", "payload", "updated_at"])
            return False

        if provider_adapter is None:
            from apps.providers.factory import ProviderFactory

            provider_adapter = ProviderFactory.get_adapter(channel=channel, tenant=otp_request.tenant)

        # Idempotency check: verify if attempt already exists and was accepted
        existing_accepted = DeliveryAttempt.objects.filter(
            otp_request=otp_request,
            status=DeliveryStatus.ACCEPTED,
        ).first()
        if existing_accepted:
            logger.info("OutboxEvent %s already processed for OTP %s", event.id, otp_request_id)
            event.payload["encrypted_otp"] = None
            if "raw_otp" in event.payload:
                event.payload["raw_otp"] = None
            event.status = OutboxStatus.COMPLETED
            event.processed_at = timezone.now()
            event.save(update_fields=["status", "processed_at", "payload", "updated_at"])
            return True

        # Dual-read fallback: decrypt encrypted_otp if present, else fallback to raw_otp
        if "encrypted_otp" in payload and payload["encrypted_otp"]:
            try:
                encrypted_bytes = base64.b64decode(payload["encrypted_otp"])
                raw_otp = decrypt_otp_code(
                    encrypted_material=encrypted_bytes,
                    tenant_id=payload.get("tenant_id", ""),
                    request_id=otp_request_id,
                )
            except Exception as dec_err:
                logger.error("Failed to decrypt OutboxEvent %s OTP payload: %s", event.id, dec_err)
                event.status = OutboxStatus.DEAD_LETTER
                event.error_message = f"Decryption failure: {dec_err}"
                event.payload["encrypted_otp"] = None
                if "raw_otp" in event.payload:
                    event.payload["raw_otp"] = None
                event.save(update_fields=["status", "error_message", "payload", "updated_at"])
                return False
        elif "raw_otp" in payload and payload["raw_otp"]:
            raw_otp = payload["raw_otp"]
        else:
            logger.error("OutboxEvent %s has no encrypted_otp or raw_otp in payload", event.id)
            event.status = OutboxStatus.DEAD_LETTER
            event.error_message = "Missing OTP payload material"
            event.save(update_fields=["status", "error_message", "updated_at"])
            return False

        # Create delivery attempt
        attempt_number = otp_request.delivery_attempts.count() + 1
        attempt = DeliveryAttempt.objects.create(
            otp_request=otp_request,
            attempt_number=attempt_number,
            channel=channel,
            provider_name=provider_adapter.__class__.__name__,
            status=DeliveryStatus.SUBMITTING,
            submitted_at=timezone.now(),
        )

        from apps.templates.services import resolve_otp_message_text

        meta_tpl_id = (otp_request.metadata or {}).get("template_id") if otp_request.metadata else None
        message_text = resolve_otp_message_text(
            tenant=otp_request.tenant,
            channel=channel,
            otp_code=raw_otp,
            ttl_minutes=max(1, ttl_seconds // 60),
            template_id=meta_tpl_id,
        )

        try:
            # External provider network call (executed outside database transaction)
            dispatch_meta = {"otp_code": raw_otp}
            if meta_tpl_id:
                dispatch_meta["template_id"] = meta_tpl_id
            result = provider_adapter.submit_message(
                recipient=recipient,
                message_text=message_text,
                correlation_id=str(attempt.id),
                metadata=dispatch_meta,
            )
        except Exception as exc:
            logger.exception("Provider dispatch exception on OutboxEvent %s: %s", event.id, exc)
            attempt.status = DeliveryStatus.UNKNOWN
            attempt.error_message = str(exc)
            attempt.save(update_fields=["status", "error_message", "updated_at"])

            event.attempts += 1
            if event.attempts >= event.max_attempts:
                event.status = OutboxStatus.DEAD_LETTER
                event.payload["encrypted_otp"] = None
                if "raw_otp" in event.payload:
                    event.payload["raw_otp"] = None
                event.error_message = str(exc)
                event.save(update_fields=["attempts", "status", "error_message", "payload", "updated_at"])
            else:
                event.status = OutboxStatus.FAILED
                event.error_message = str(exc)
                event.save(update_fields=["attempts", "status", "error_message", "updated_at"])
            return False

        # Evaluate provider outcome atomically with wallet mutations
        with transaction.atomic():
            now = timezone.now()
            attempt.provider_reference_id = result.provider_reference_id or ""
            attempt.error_code = result.error_code or ""
            attempt.error_message = result.error_message or ""
            attempt.raw_response_redacted = result.raw_response_redacted

            if result.outcome == ProviderOutcome.ACCEPTED:
                attempt.status = DeliveryStatus.ACCEPTED
                attempt.accepted_at = now
                attempt.save()

                from datetime import timedelta
                otp_request.status = OtpStatus.ACTIVE
                otp_request.activated_at = now
                otp_request.expires_at = now + timedelta(seconds=otp_request.ttl_seconds)
                otp_request.save(update_fields=["status", "activated_at", "expires_at", "updated_at"])

                # Capture wallet reservation exactly once
                WalletService.capture_reservation(
                    tenant=otp_request.tenant,
                    amount_paise=estimated_charge,
                    reference_id=str(otp_request.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"Outbox OTP dispatch confirmed to {recipient[:4]}***{recipient[-2:]}",
                )

            elif result.outcome == ProviderOutcome.REJECTED:
                attempt.status = DeliveryStatus.REJECTED
                attempt.save()

                otp_request.status = OtpStatus.REJECTED
                otp_request.save(update_fields=["status", "updated_at"])

                # Deduct/capture service fee even when provider rejects
                WalletService.capture_reservation(
                    tenant=otp_request.tenant,
                    amount_paise=estimated_charge,
                    reference_id=str(otp_request.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"Outbox OTP dispatch charged ({otp_request.channel}, REJECTED: {result.error_code or 'PROVIDER_REJECTED'})",
                )

            else:  # UNKNOWN / Timeout
                attempt.status = DeliveryStatus.UNKNOWN
                attempt.save()

                otp_request.status = OtpStatus.RECONCILIATION_REQUIRED
                otp_request.save(update_fields=["status", "updated_at"])

            event.payload["encrypted_otp"] = None
            if "raw_otp" in event.payload:
                event.payload["raw_otp"] = None
            event.status = OutboxStatus.COMPLETED
            event.processed_at = now
            event.save(update_fields=["status", "processed_at", "payload", "updated_at"])

        return True
