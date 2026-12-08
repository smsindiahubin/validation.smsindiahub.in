import hmac
import logging
import re
from datetime import timedelta
from typing import Any, Dict, Optional

from django.db import transaction
from django.utils import timezone

from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.pricing.models import ChannelType
from apps.pricing.services import PricingService
from apps.providers.adapters.base import ProviderOutcome
from apps.providers.factory import ProviderFactory
from apps.wallet.services import WalletService
from common.exceptions import (
    InsufficientBalanceException,
    InvalidOtpException,
    InvalidOtpStatusException,
    OtpExpiredException,
    OtpLockedException,
    OtpRequestNotFoundException,
    RecipientCooldownException,
    UnsupportedFallbackActionException,
    ValidationException,
)

logger = logging.getLogger(__name__)


class FallbackAction(str):
    REGENERATE = "REGENERATE"
    REUSE = "REUSE"


class ChannelFallbackService:
    """
    Policy-driven channel fallback engine.
    Controls transition from failed or degraded primary channel (e.g. SMS)
    to secondary fallback channels (WhatsApp, Voice, Email).

    INVARIANTS:
    1. Zero concurrent valid codes: Only ONE active HMAC digest in PostgreSQL.
    2. Single-Code Security: Same-code REUSE is disallowed under zero-plaintext HMAC storage.
       REGENERATE atomically invalidates previous code in DB before dispatch.
    3. Abuse Limit Continuity: Total incorrect attempts are preserved across channels.
    4. Anti-Redirection Protection: Phone number cannot be changed; Email fallback requires pre-authorization.
    5. Atomic financial integrity: Separate price resolution, two-phase reservation & capture per attempt.
    6. State transition safety: Terminal OTP states (VERIFIED, LOCKED, EXPIRED) cannot be fallen back.
    """

    @classmethod
    def trigger_fallback(
        cls,
        tenant,
        request_id: str,
        target_channel: Optional[str] = None,
        otp_action: Optional[str] = None,
        provider_adapter=None,
        custom_recipient: Optional[str] = None,
        existing_code: Optional[str] = None,
        idempotency_key: str = "",
    ) -> Dict[str, Any]:
        with transaction.atomic():
            # 1. Lock OtpRequest row
            try:
                otp_request = (
                    OtpRequest.objects.select_for_update()
                    .select_related("tenant", "application")
                    .get(id=request_id, tenant=tenant)
                )
            except (OtpRequest.DoesNotExist, ValueError):
                raise OtpRequestNotFoundException(f"OTP request {request_id} not found.")

            now = timezone.now()

            # 2. Invariant Check: Verify request eligibility
            if otp_request.status == OtpStatus.VERIFIED:
                raise InvalidOtpStatusException("Cannot trigger fallback on an already verified OTP.")
            if otp_request.status == OtpStatus.LOCKED:
                raise OtpLockedException("Cannot trigger fallback on a locked OTP request.")
            if otp_request.status == OtpStatus.EXPIRED or (otp_request.expires_at and now >= otp_request.expires_at):
                otp_request.status = OtpStatus.EXPIRED
                otp_request.encrypted_otp_material = None
                otp_request.save(update_fields=["status", "encrypted_otp_material", "updated_at"])
                raise OtpExpiredException("Cannot trigger fallback on an expired OTP request.")

            # Invariant: Abuse protections cannot be reset
            if otp_request.attempts_count >= otp_request.max_attempts:
                otp_request.status = OtpStatus.LOCKED
                otp_request.encrypted_otp_material = None
                otp_request.save(update_fields=["status", "encrypted_otp_material", "updated_at"])
                raise OtpLockedException("Maximum attempts already exceeded. This OTP is locked.")

            policy_snapshot = otp_request.policy_snapshot or {}
            resend_limit = policy_snapshot.get("resend_limit", 3)
            if otp_request.resend_count >= resend_limit:
                raise ValidationException(
                    f"Maximum allowed resend/fallback operations ({resend_limit}) exceeded for this OTP session."
                )

            # 3. Resolve and Validate REUSE vs REGENERATE Action
            effective_action = (
                otp_action.upper()
                if otp_action
                else policy_snapshot.get("fallback_otp_action", FallbackAction.REGENERATE)
            )

            if effective_action not in [FallbackAction.REUSE, FallbackAction.REGENERATE]:
                raise UnsupportedFallbackActionException(f"Unsupported fallback action '{effective_action}'.")

            if effective_action == FallbackAction.REUSE and not otp_request.encrypted_otp_material:
                raise UnsupportedFallbackActionException(
                    "Same-code OTP reuse is unsupported under the zero-plaintext HMAC security policy "
                    "when recoverable encrypted material was not captured. Please specify otp_action='REGENERATE'."
                )

            policy = OtpPolicy.objects.filter(tenant=tenant, is_default=True).first()
            if not target_channel or not str(target_channel).strip():
                tried_channels = {otp_request.channel} | set(
                    otp_request.delivery_attempts.values_list("channel", flat=True)
                )
                configured_order = (
                    list(policy.fallback_channels or [])
                    if policy and policy.fallback_channels
                    else [
                        c
                        for c in [ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL, ChannelType.SMS]
                        if c != otp_request.channel
                    ]
                )
                next_channel = next((ch for ch in configured_order if ch not in tried_channels), None)
                if not next_channel:
                    raise ValidationException(
                        "All configured fallback channels have already been attempted for this OTP session."
                    )
                target_channel = next_channel
            else:
                target_channel = str(target_channel).strip().upper()

            # 4. Fallback Cooldown Enforcement (bypass cooldown if previous attempt already failed)
            cooldown_seconds = policy.cooldown_seconds if policy else 10
            last_attempt = otp_request.delivery_attempts.order_by("-submitted_at").first()
            if (
                last_attempt
                and last_attempt.submitted_at
                and last_attempt.status not in (DeliveryStatus.REJECTED, DeliveryStatus.DELIVERY_FAILED)
            ):
                elapsed = (now - last_attempt.submitted_at).total_seconds()
                if elapsed < cooldown_seconds:
                    remaining = int(cooldown_seconds - elapsed)
                    raise RecipientCooldownException(
                        f"Please wait {max(1, remaining)}s before triggering another fallback attempt.",
                        details={"remaining_seconds": max(1, remaining)},
                    )

            # 5. Anti-Redirection Protection & Recipient Authorization
            if target_channel in [ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE]:
                if custom_recipient and custom_recipient.strip() != otp_request.recipient:
                    raise ValidationException("Redirecting OTP to a different phone destination is strictly prohibited.")
                recipient_destination = otp_request.recipient
            elif target_channel == ChannelType.EMAIL:
                authorized_email = otp_request.metadata.get("authorized_email") if otp_request.metadata else None
                if not custom_recipient:
                    if authorized_email:
                        recipient_destination = authorized_email
                    elif "@" in otp_request.recipient:
                        recipient_destination = otp_request.recipient
                    else:
                        raise ValidationException(
                            "Email fallback is not authorized. No pre-registered authorized email exists for this recipient."
                        )
                else:
                    cleaned_email = custom_recipient.strip().lower()
                    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned_email):
                        raise ValidationException("Target channel EMAIL requires a valid email address.")

                    if "@" in otp_request.recipient:
                        if cleaned_email != otp_request.recipient.strip().lower():
                            raise ValidationException("Redirecting OTP to a different email destination is strictly prohibited.")
                    else:
                        if not authorized_email:
                            raise ValidationException(
                                "Email fallback is not authorized. No pre-registered authorized email exists for this recipient."
                            )
                        if cleaned_email != authorized_email.strip().lower():
                            raise ValidationException(
                                f"Destination email '{custom_recipient}' is not authorized for this session."
                            )
                    recipient_destination = cleaned_email
            else:
                raise ValidationException(f"Channel '{target_channel}' is not supported for fallback.")

            # 5. Resolve Applicable Price Snapshot for Fallback Channel
            fallback_price_snapshot = PricingService.create_snapshot(
                tenant=tenant,
                channel=target_channel,
                route="DEFAULT",
            )
            estimated_fee_paise = fallback_price_snapshot.selling_price_paise

            # 6. Prepare OTP Payload (REUSE vs REGENERATE)
            from apps.otp.services import OtpService

            if effective_action == FallbackAction.REUSE:
                from apps.otp.crypto import decrypt_otp_code

                try:
                    raw_code = decrypt_otp_code(
                        otp_request.encrypted_otp_material,
                        str(tenant.id),
                        str(otp_request.id),
                    )
                except Exception as exc:
                    raise ValidationException(f"Cryptographic recovery of OTP code failed: {str(exc)}")

                if not hmac.compare_digest(OtpService.hash_otp(raw_code), otp_request.hashed_otp):
                    raise ValidationException("Recovered OTP code fails authoritative HMAC digest verification.")

                # In-flight status immediately prevents race conditions
                otp_request.status = OtpStatus.AWAITING_PROVIDER_RESULT
                otp_request.save(update_fields=["status", "updated_at"])
            else:  # REGENERATE
                raw_code = OtpService.generate_raw_code(
                    length=otp_request.otp_length,
                    alphabet_type=policy_snapshot.get("alphabet", "NUMERIC"),
                    generation_rule=policy_snapshot.get("generation_rule", "NUMERIC_STANDARD"),
                )
                otp_request.hashed_otp = OtpService.hash_otp(raw_code)
                if policy_snapshot.get("fallback_otp_action") == FallbackAction.REUSE:
                    from apps.otp.crypto import encrypt_otp_code

                    otp_request.encrypted_otp_material = encrypt_otp_code(
                        raw_code, str(tenant.id), str(otp_request.id)
                    )
                else:
                    otp_request.encrypted_otp_material = None

                otp_request.status = OtpStatus.AWAITING_PROVIDER_RESULT
                otp_request.save(update_fields=["hashed_otp", "encrypted_otp_material", "status", "updated_at"])

            from apps.templates.services import resolve_otp_message_text

            meta_tpl_id = (otp_request.metadata or {}).get("template_id") if otp_request.metadata else None
            message_text = resolve_otp_message_text(
                tenant=tenant,
                channel=target_channel,
                otp_code=raw_code,
                ttl_minutes=max(1, otp_request.ttl_seconds // 60),
                template_id=meta_tpl_id,
            )

            # 8. Atomically Reserve Fallback Channel Fee
            next_attempt_num = otp_request.delivery_attempts.count() + 1
            reservation_ref = f"{otp_request.id}:fallback:{target_channel}:{next_attempt_num}"

            WalletService.reserve_funds(
                tenant=tenant,
                amount_paise=estimated_fee_paise,
                reference_id=reservation_ref,
                reference_type="OTP_FALLBACK",
                description=f"Fallback fee reservation ({target_channel}) to {recipient_destination[:4]}***",
                metadata={"otp_request_id": str(otp_request.id), "target_channel": target_channel},
            )

            # Record attempt entry in SUBMITTING status
            if provider_adapter is None:
                provider_adapter = ProviderFactory.get_adapter(target_channel, tenant=tenant)

            attempt = DeliveryAttempt.objects.create(
                otp_request=otp_request,
                attempt_number=next_attempt_num,
                channel=target_channel,
                provider_name=provider_adapter.__class__.__name__,
                status=DeliveryStatus.SUBMITTING,
                submitted_at=timezone.now(),
            )

        # 9. Provider Submission (outside DB transaction to prevent holding locks)
        dispatch_meta = {"otp_code": raw_code}
        if meta_tpl_id:
            dispatch_meta["template_id"] = meta_tpl_id
        result = provider_adapter.submit_message(
            recipient=recipient_destination,
            message_text=message_text,
            correlation_id=str(attempt.id),
            metadata=dispatch_meta,
        )

        # 10. Evaluate Provider Outcome & Update Authoritative States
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

                # Update active channel, recipient, status, and increment resend count
                otp_request.channel = target_channel
                otp_request.recipient = recipient_destination
                otp_request.status = OtpStatus.ACTIVE
                otp_request.resend_count += 1

                # Invariant: REUSE NEVER EXTENDS ORIGINAL EXPIRY!
                # Only REGENERATE resets the activation & expiry timestamp.
                if effective_action == FallbackAction.REGENERATE:
                    otp_request.activated_at = now
                    otp_request.expires_at = now + timedelta(seconds=otp_request.ttl_seconds)

                otp_request.save(
                    update_fields=[
                        "channel",
                        "recipient",
                        "status",
                        "activated_at",
                        "expires_at",
                        "resend_count",
                        "updated_at",
                    ]
                )

                # Capture fallback charge
                WalletService.capture_reservation(
                    tenant=tenant,
                    amount_paise=estimated_fee_paise,
                    reference_id=reservation_ref,
                    reference_type="OTP_FALLBACK",
                    description=f"Fallback dispatch accepted ({target_channel}) to {recipient_destination[:4]}***",
                )

                logger.info("Fallback succeeded for OTP %s on channel %s", otp_request.id, target_channel)

            elif result.outcome == ProviderOutcome.REJECTED:
                attempt.status = DeliveryStatus.REJECTED
                attempt.save()

                # Revert status to REJECTED if provider definitively failed
                otp_request.status = OtpStatus.REJECTED
                otp_request.save(update_fields=["status", "updated_at"])

                # Deduct/capture fallback service fee even when provider rejects
                WalletService.capture_reservation(
                    tenant=tenant,
                    amount_paise=estimated_fee_paise,
                    reference_id=reservation_ref,
                    reference_type="OTP_FALLBACK",
                    description=f"Fallback dispatch charged ({target_channel}, REJECTED: {result.error_code or 'PROVIDER_REJECTED'})",
                )

            else:  # UNKNOWN
                attempt.status = DeliveryStatus.UNKNOWN
                attempt.save()
                otp_request.status = OtpStatus.RECONCILIATION_REQUIRED
                otp_request.save(update_fields=["status", "updated_at"])

        return {
            "request_id": str(otp_request.id),
            "fallback_channel": target_channel,
            "channel": target_channel,
            "outcome": result.outcome.value,
            "attempt_number": next_attempt_num,
            "provider_reference_id": result.provider_reference_id,
            "error_code": result.error_code or "",
            "error_message": result.error_message or "",
            "status": otp_request.status,
            "otp_action_applied": effective_action,
            "resend_count": otp_request.resend_count,
            "raw_code": raw_code if result.outcome == ProviderOutcome.ACCEPTED else None,
        }
