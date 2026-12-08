import hashlib
import hmac
import logging
import secrets
import string
import uuid
from datetime import timedelta
from typing import Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.pricing.models import ChannelType
from apps.pricing.services import PricingService
from apps.providers.adapters.base import ProviderOutcome
from apps.providers.adapters.mock_sms import MockSmsProviderAdapter
from apps.wallet.services import WalletService
from common.exceptions import (
    IdempotencyConflictException,
    InvalidOtpException,
    OtpAlreadyVerifiedException,
    OtpExpiredException,
    OtpLockedException,
    OtpNotActiveException,
    OtpRequestNotFoundException,
    RecipientCooldownException,
    ValidationException,
)

logger = logging.getLogger(__name__)


class OtpService:
    """
    Central Authoritative OTP Generation & Verification Engine.
    PostgreSQL is the single source of truth for all verification state transitions.
    Raw OTP codes are never logged, never stored in plaintext, and never returned in verification APIs.
    """

    @classmethod
    def get_hmac_secret(cls) -> str:
        return getattr(settings, "OTP_HMAC_SECRET_KEY", None) or settings.SECRET_KEY

    @classmethod
    def hash_otp(cls, raw_otp: str) -> str:
        secret = cls.get_hmac_secret().encode("utf-8")
        return hmac.new(secret, raw_otp.encode("utf-8"), hashlib.sha256).hexdigest()

    @classmethod
    def generate_raw_code(
        cls,
        length: int = 6,
        alphabet_type: str = "NUMERIC",
        generation_rule: str = "NUMERIC_STANDARD",
    ) -> str:
        """
        Cryptographically secure OTP generation using secrets.choice.
        Preserves leading zeroes as string output.
        """
        if generation_rule == "ALPHANUMERIC_NO_AMBIGUOUS" or alphabet_type == "ALPHANUMERIC_NO_AMBIGUOUS":
            # Exclude visually ambiguous characters: 0, O, o, 1, I, l
            chars = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
        elif alphabet_type == "ALPHANUMERIC" or generation_rule == "ALPHANUMERIC_STANDARD":
            chars = string.ascii_uppercase + string.digits
        else:
            chars = string.digits
        return "".join(secrets.choice(chars) for _ in range(length))

    @classmethod
    def get_or_create_default_policy(cls, tenant) -> OtpPolicy:
        existing = OtpPolicy.objects.filter(tenant=tenant, is_default=True).order_by("created_at").first()
        if existing:
            return existing

        from django.db import IntegrityError

        try:
            with transaction.atomic():
                policy, _ = OtpPolicy.objects.get_or_create(
                    tenant=tenant,
                    is_default=True,
                    defaults={
                        "name": "Standard OTP Policy",
                        "version": 1,
                        "otp_length": 6,
                        "alphabet": "NUMERIC",
                        "generation_rule": "NUMERIC_STANDARD",
                        "ttl_seconds": 300,
                        "max_attempts": 3,
                        "cooldown_seconds": 60,
                        "resend_limit": 3,
                        "fallback_otp_action": "REGENERATE",
                        "resend_otp_action": "REGENERATE",
                        "max_recipient_requests_per_window": 5,
                        "recipient_window_seconds": 3600,
                        "max_daily_requests_per_recipient": 10,
                        "allowed_channels": [ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL],
                        "primary_channel": ChannelType.SMS,
                        "fallback_channels": [ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL],
                        "max_queue_age_seconds": 60,
                    },
                )
                return policy
        except IntegrityError:
            return OtpPolicy.objects.filter(tenant=tenant, is_default=True).order_by("created_at").first()

    @classmethod
    def create_and_dispatch_otp(
        cls,
        tenant,
        application,
        recipient: str,
        channel: str = ChannelType.SMS,
        idempotency_key: str = "",
        reference_id: str = "",
        provider_adapter=None,
        authorized_email: str = "",
        template_id: str = "",
        auto_fallback: bool = False,
    ) -> Tuple[OtpRequest, Optional[str], bool]:
        """
        Creates an OTP request, reserves funds atomically, submits to provider,
        and captures/releases funds based on the outcome.

        Returns: (otp_request, raw_otp_for_delivery, is_duplicate)
        """
        # 1. Idempotency Check
        if idempotency_key:
            existing = OtpRequest.objects.filter(
                tenant=tenant,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                logger.info("Idempotent replay detected for key %s (OTP %s)", idempotency_key, existing.id)
                return existing, None, True

        policy = cls.get_or_create_default_policy(tenant)
        now = timezone.now()

        # 2. Channel Enablement Verification
        allowed_channels = policy.allowed_channels or [
            ChannelType.SMS,
            ChannelType.WHATSAPP,
            ChannelType.VOICE,
            ChannelType.EMAIL,
        ]
        if channel not in allowed_channels:
            raise ValidationException(f"Channel '{channel}' is not enabled in your tenant OTP policy.")

        # 3. Resolve Applicable Price Snapshot
        price_snapshot = PricingService.create_snapshot(
            tenant=tenant,
            channel=channel,
            route="DEFAULT",
        )
        estimated_charge_paise = price_snapshot.selling_price_paise

        # 4. Generate Raw OTP and Keyed Digest
        raw_otp = cls.generate_raw_code(
            length=policy.otp_length,
            alphabet_type=policy.alphabet,
            generation_rule=policy.generation_rule,
        )
        hashed_otp = cls.hash_otp(raw_otp)

        # 5. Cryptographic Material Preparation for REUSE if Enabled
        req_id = uuid.uuid4()
        encrypted_material = None
        if policy.fallback_otp_action == "REUSE" or policy.resend_otp_action == "REUSE":
            from apps.otp.crypto import encrypt_otp_code

            encrypted_material = encrypt_otp_code(raw_otp, str(tenant.id), str(req_id))

        # 6. Atomic Invalidation, Rate-Limiting & Reservation under Exclusive Lock
        with transaction.atomic():
            # Invariant: Atomic synchronization per (tenant, recipient) prevents concurrent rate-limit bypasses
            from django.db import connection
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_advisory_xact_lock(hashtext(%s));",
                        [f"otp_rate_limit:{tenant.id}:{recipient}"]
                    )

            # Recipient Cooldown Enforcement (atomic under lock)
            now = timezone.now()
            cooldown_cutoff = now - timedelta(seconds=policy.cooldown_seconds)
            recent_request = (
                OtpRequest.objects.filter(
                    tenant=tenant,
                    recipient=recipient,
                    channel=channel,
                    created_at__gte=cooldown_cutoff,
                )
                .exclude(status__in=[OtpStatus.REJECTED, OtpStatus.EXPIRED, OtpStatus.LOCKED])
                .first()
            )
            if recent_request:
                remaining_cooldown = int(
                    (recent_request.created_at + timedelta(seconds=policy.cooldown_seconds) - now).total_seconds()
                )
                raise RecipientCooldownException(
                    f"Please wait {max(1, remaining_cooldown)} second(s) before requesting another OTP.",
                    details={"remaining_seconds": max(1, remaining_cooldown)},
                )

            # Sliding-Window Recipient Limit Enforcement (atomic under lock)
            window_cutoff = now - timedelta(seconds=policy.recipient_window_seconds)
            window_count = (
                OtpRequest.objects.filter(
                    tenant=tenant,
                    recipient=recipient,
                    created_at__gte=window_cutoff,
                )
                .exclude(status=OtpStatus.REJECTED)
                .count()
            )
            if window_count >= policy.max_recipient_requests_per_window:
                raise RecipientCooldownException(
                    f"Recipient has reached the limit of {policy.max_recipient_requests_per_window} OTP requests "
                    f"for the current {policy.recipient_window_seconds // 60}m window.",
                    details={"window_limit": policy.max_recipient_requests_per_window},
                )

            # Daily Recipient Limit Enforcement (atomic under lock)
            daily_cutoff = now - timedelta(days=1)
            daily_count = (
                OtpRequest.objects.filter(
                    tenant=tenant,
                    recipient=recipient,
                    created_at__gte=daily_cutoff,
                )
                .exclude(status=OtpStatus.REJECTED)
                .count()
            )
            if daily_count >= policy.max_daily_requests_per_recipient:
                raise RecipientCooldownException(
                    f"Recipient has reached the daily limit of {policy.max_daily_requests_per_recipient} OTP requests.",
                    details={"daily_limit": policy.max_daily_requests_per_recipient},
                )

            # Invariant: At most one valid active OTP per tenant, application, and recipient context
            prior_active = (
                OtpRequest.objects.select_for_update()
                .filter(
                    tenant=tenant,
                    application=application,
                    recipient=recipient,
                    status__in=[OtpStatus.ACTIVE, OtpStatus.QUEUED, OtpStatus.AWAITING_PROVIDER_RESULT],
                )
            )
            for prior in prior_active:
                prior.status = OtpStatus.EXPIRED
                prior.encrypted_otp_material = None  # Zero-recoverable cryptographic erasure
                prior.save(update_fields=["status", "encrypted_otp_material", "updated_at"])
                logger.info(
                    "Atomically invalidated prior active OTP %s for recipient %s upon new request",
                    prior.id,
                    recipient[:4] + "***",
                )

            req_metadata = {}
            clean_auth_email = (authorized_email or "").strip().lower()
            if clean_auth_email:
                req_metadata["authorized_email"] = clean_auth_email
            clean_tpl_id = (template_id or "").strip()
            if clean_tpl_id:
                req_metadata["template_id"] = clean_tpl_id

            otp_request = OtpRequest.objects.create(
                id=req_id,
                tenant=tenant,
                application=application,
                channel=channel,
                recipient=recipient,
                hashed_otp=hashed_otp,
                encrypted_otp_material=encrypted_material,
                otp_length=policy.otp_length,
                status=OtpStatus.QUEUED,
                attempts_count=0,
                max_attempts=policy.max_attempts,
                ttl_seconds=policy.ttl_seconds,
                max_queue_age_seconds=policy.max_queue_age_seconds,
                idempotency_key=idempotency_key,
                reference_id=reference_id,
                policy_snapshot=policy.to_snapshot(),
                applied_price_snapshot=price_snapshot,
                metadata=req_metadata,
            )

            # Reserve funds before submission
            WalletService.reserve_funds(
                tenant=tenant,
                amount_paise=estimated_charge_paise,
                reference_id=str(otp_request.id),
                reference_type="OTP_ATTEMPT",
                description=f"Estimated OTP fee ({channel}) to {recipient[:4]}***{recipient[-2:]}",
                metadata={"otp_request_id": str(otp_request.id), "channel": channel},
            )

        # 6. Provider Submission (outside the DB transaction to avoid blocking locks)
        if provider_adapter is None:
            from apps.providers.factory import ProviderFactory
            provider_adapter = ProviderFactory.get_adapter(channel=channel, tenant=tenant)

        attempt = DeliveryAttempt.objects.create(
            otp_request=otp_request,
            attempt_number=1,
            channel=channel,
            provider_name=provider_adapter.__class__.__name__,
            status=DeliveryStatus.SUBMITTING,
            submitted_at=timezone.now(),
        )

        from apps.templates.services import resolve_otp_message_text

        message_text = resolve_otp_message_text(
            tenant=tenant,
            channel=channel,
            otp_code=raw_otp,
            ttl_minutes=max(1, policy.ttl_seconds // 60),
            template_id=clean_tpl_id,
        )
        dispatch_meta = {"otp_code": raw_otp}
        if clean_tpl_id:
            dispatch_meta["template_id"] = clean_tpl_id
        result = provider_adapter.submit_message(
            recipient=recipient,
            message_text=message_text,
            correlation_id=str(attempt.id),
            metadata=dispatch_meta,
        )

        # 7. Evaluate Provider Outcome & Update Authoritative States
        with transaction.atomic():
            attempt_time = timezone.now()
            attempt.provider_reference_id = result.provider_reference_id or ""
            attempt.error_code = result.error_code or ""
            attempt.error_message = result.error_message or ""
            attempt.raw_response_redacted = result.raw_response_redacted

            if result.outcome == ProviderOutcome.ACCEPTED:
                attempt.status = DeliveryStatus.ACCEPTED
                attempt.accepted_at = attempt_time
                attempt.save()

                # Start customer-visible validity TTL countdown now
                otp_request.status = OtpStatus.ACTIVE
                otp_request.activated_at = attempt_time
                otp_request.expires_at = attempt_time + timedelta(seconds=otp_request.ttl_seconds)
                otp_request.save(update_fields=["status", "activated_at", "expires_at", "updated_at"])

                # Capture reservation exactly once
                WalletService.capture_reservation(
                    tenant=tenant,
                    amount_paise=estimated_charge_paise,
                    reference_id=str(otp_request.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"OTP dispatch confirmed ({channel}) to {recipient[:4]}***{recipient[-2:]}",
                )

            elif result.outcome == ProviderOutcome.REJECTED:
                attempt.status = DeliveryStatus.REJECTED
                attempt.save()

                otp_request.status = OtpStatus.REJECTED
                otp_request.save(update_fields=["status", "updated_at"])

                # Deduct/capture service fee even when provider rejects (SMS/WHATSAPP/VOICE/EMAIL)
                WalletService.capture_reservation(
                    tenant=tenant,
                    amount_paise=estimated_charge_paise,
                    reference_id=str(otp_request.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"OTP dispatch charged ({channel}, REJECTED: {result.error_code or 'PROVIDER_REJECTED'}) to {recipient[:4]}***{recipient[-2:]}",
                )

            else:  # UNKNOWN / Timeout
                attempt.status = DeliveryStatus.UNKNOWN
                attempt.save()

                otp_request.status = OtpStatus.RECONCILIATION_REQUIRED
                otp_request.save(update_fields=["status", "updated_at"])
                logger.warning(
                    "Delivery attempt for OTP %s ended in UNKNOWN state. Flagged for reconciliation.",
                    otp_request.id,
                )

        if auto_fallback and result.outcome == ProviderOutcome.REJECTED:
            from apps.delivery.fallback import ChannelFallbackService, FallbackAction

            fallback_seq = [
                ch for ch in (policy.fallback_channels or [])
                if ch != channel
            ]
            for fb_channel in fallback_seq:
                if fb_channel == ChannelType.EMAIL and "@" not in recipient and not clean_auth_email:
                    continue
                if fb_channel in (ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE) and "@" in recipient:
                    continue
                try:
                    fb_action = policy.fallback_otp_action or FallbackAction.REGENERATE
                    if fb_action == FallbackAction.REUSE and not otp_request.encrypted_otp_material:
                        fb_action = FallbackAction.REGENERATE
                    fb_res = ChannelFallbackService.trigger_fallback(
                        tenant=tenant,
                        request_id=str(otp_request.id),
                        target_channel=fb_channel,
                        otp_action=fb_action,
                    )
                    otp_request.refresh_from_db()
                    if fb_res.get("outcome") == ProviderOutcome.ACCEPTED.value:
                        raw_otp = fb_res.get("raw_code") or raw_otp
                        break
                except Exception as fb_exc:
                    logger.warning(
                        "Auto-fallback on %s for OTP %s failed: %s",
                        fb_channel,
                        otp_request.id,
                        fb_exc,
                    )
                    continue

        return otp_request, raw_otp, False

    @classmethod
    def verify_otp(cls, tenant, request_id: str, candidate_code: str) -> dict:
        """
        Atomically verifies an OTP code against PostgreSQL authoritative state.
        Row-level locks prevent race conditions and guarantee single-use consumption.
        State mutations (attempt increments, lockouts, expirations) are durably committed
        before returning or raising domain exceptions.
        """
        now = timezone.now()

        # Step 1: Durably evaluate and commit state inside a short atomic transaction
        with transaction.atomic():
            try:
                otp_request = OtpRequest.objects.select_for_update().get(id=request_id, tenant=tenant)
            except (OtpRequest.DoesNotExist, ValueError):
                raise OtpRequestNotFoundException(f"No active OTP request found for ID '{request_id}'.")

            # Invariant: Cannot re-verify an already verified OTP
            if otp_request.status == OtpStatus.VERIFIED:
                raise OtpAlreadyVerifiedException("This OTP has already been verified and cannot be reused.")

            # Invariant: Cannot verify a locked OTP
            if otp_request.status == OtpStatus.LOCKED:
                raise OtpLockedException("This OTP is locked due to excessive invalid attempts.")

            # Expiry Check
            is_expired = False
            if otp_request.status == OtpStatus.EXPIRED or (otp_request.expires_at and now >= otp_request.expires_at):
                otp_request.status = OtpStatus.EXPIRED
                otp_request.encrypted_otp_material = None  # Zero-recoverable cryptographic erasure
                otp_request.save(update_fields=["status", "encrypted_otp_material", "updated_at"])
                is_expired = True

            is_locked = False
            is_valid = False

            if not is_expired:
                if otp_request.status != OtpStatus.ACTIVE:
                    raise OtpNotActiveException(
                        f"OTP is currently in '{otp_request.status}' state and cannot be verified."
                    )

                if otp_request.attempts_count >= otp_request.max_attempts:
                    otp_request.status = OtpStatus.LOCKED
                    otp_request.encrypted_otp_material = None
                    otp_request.save(update_fields=["status", "encrypted_otp_material", "updated_at"])
                    is_locked = True
                else:
                    # Constant-time digest comparison
                    candidate_digest = cls.hash_otp(candidate_code.strip())
                    is_valid = hmac.compare_digest(candidate_digest, otp_request.hashed_otp)

                    if is_valid:
                        otp_request.status = OtpStatus.VERIFIED
                        otp_request.verified_at = now
                        otp_request.encrypted_otp_material = None  # Zero-recoverable cryptographic erasure on success
                        otp_request.save(update_fields=["status", "verified_at", "encrypted_otp_material", "updated_at"])
                    else:
                        otp_request.attempts_count += 1
                        if otp_request.attempts_count >= otp_request.max_attempts:
                            otp_request.status = OtpStatus.LOCKED
                            otp_request.encrypted_otp_material = None
                            is_locked = True
                        otp_request.save(update_fields=["attempts_count", "status", "encrypted_otp_material", "updated_at"])

        # Step 2: Raise domain exceptions after durable database commit
        if is_expired:
            raise OtpExpiredException("This OTP has expired. Please request a new verification code.")

        if is_locked:
            raise OtpLockedException("Incorrect OTP. Maximum attempts exceeded. This OTP is now locked.")

        if not is_valid:
            remaining = otp_request.max_attempts - otp_request.attempts_count
            raise InvalidOtpException(
                f"Incorrect verification code. {remaining} attempt(s) remaining.",
                details={"remaining_attempts": remaining},
            )

        logger.info(
            "OTP request %s successfully verified for tenant %s",
            otp_request.id,
            tenant.name,
        )

        return {
            "request_id": str(otp_request.id),
            "status": OtpStatus.VERIFIED,
            "verified_at": otp_request.verified_at.isoformat(),
            "message": "OTP verification successful.",
        }
