import logging
from datetime import timedelta
from typing import Dict

from django.db import transaction
from django.utils import timezone

from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpRequest, OtpStatus
from apps.wallet.services import WalletService

logger = logging.getLogger(__name__)


class DeliveryReconciliationService:
    """
    Operational reconciliation engine for ambiguous telecom outcomes.
    Enforces the rule that timeout/unknown results must NOT blindly retry or prematurely charge/refund.
    Reconciles authoritative state using provider lookup/callbacks and settles wallet reservations.
    """

    @classmethod
    def reconcile_attempt(
        cls,
        attempt: DeliveryAttempt,
        confirmed_accepted: bool,
        notes: str = "",
    ) -> bool:
        """
        Reconciles a single ambiguous delivery attempt and settles its financial reservation.
        """
        with transaction.atomic():
            attempt = DeliveryAttempt.objects.select_for_update().get(id=attempt.id)
            otp_req = OtpRequest.objects.select_for_update().get(id=attempt.otp_request_id)

            if attempt.status != DeliveryStatus.UNKNOWN and otp_req.status != OtpStatus.RECONCILIATION_REQUIRED:
                logger.info("Attempt %s is not in an ambiguous state (%s)", attempt.id, attempt.status)
                return False

            now = timezone.now()
            estimated_charge = otp_req.applied_price_snapshot.selling_price_paise if otp_req.applied_price_snapshot else 18

            if confirmed_accepted:
                attempt.status = DeliveryStatus.ACCEPTED
                attempt.accepted_at = now
                attempt.error_message = f"Reconciled: {notes}" if notes else "Reconciled as Accepted"
                attempt.save()

                otp_req.status = OtpStatus.ACTIVE
                otp_req.activated_at = now
                otp_req.expires_at = now + timedelta(seconds=otp_req.ttl_seconds)
                otp_req.save(update_fields=["status", "activated_at", "expires_at", "updated_at"])

                # Capture reservation exactly once
                WalletService.capture_reservation(
                    tenant=otp_req.tenant,
                    amount_paise=estimated_charge,
                    reference_id=str(otp_req.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"Reconciled: OTP confirmed accepted ({otp_req.channel})",
                )
                logger.info("Reconciled attempt %s as ACCEPTED (captured %dp)", attempt.id, estimated_charge)

            else:
                attempt.status = DeliveryStatus.REJECTED
                attempt.error_message = f"Reconciled: {notes}" if notes else "Reconciled as Rejected"
                attempt.save()

                otp_req.status = OtpStatus.REJECTED
                otp_req.save(update_fields=["status", "updated_at"])

                # Release reservation exactly once
                WalletService.release_reservation(
                    tenant=otp_req.tenant,
                    amount_paise=estimated_charge,
                    reference_id=str(otp_req.id),
                    reference_type="OTP_ATTEMPT",
                    description=f"Reconciled: OTP unsubmitted / rejected: {notes}",
                )
                logger.info("Reconciled attempt %s as REJECTED (released %dp)", attempt.id, estimated_charge)

            return True

    @classmethod
    def reconcile_stale_unknown_attempts(cls, stale_minutes: int = 10) -> Dict[str, int]:
        """
        Resolves aged ambiguous DeliveryAttempt(UNKNOWN) rows whose provider callback/timeout
        exceeded stale_minutes, releasing orphaned wallet reservations cleanly.
        """
        cutoff = timezone.now() - timedelta(minutes=max(1, int(stale_minutes)))
        stale_ids = list(
            DeliveryAttempt.objects.filter(
                status=DeliveryStatus.UNKNOWN,
                submitted_at__lte=cutoff,
            ).values_list("id", flat=True)[:200]
        )
        settled = 0
        skipped = 0
        for aid in stale_ids:
            try:
                attempt = DeliveryAttempt.objects.get(id=aid)
                ok = cls.reconcile_attempt(
                    attempt,
                    confirmed_accepted=False,
                    notes=f"Auto-released stale UNKNOWN delivery after {stale_minutes}m timeout",
                )
                if ok:
                    settled += 1
                else:
                    skipped += 1
            except Exception as exc:
                logger.warning("Failed to auto-reconcile attempt %s: %s", aid, exc)
                skipped += 1
        return {"checked": len(stale_ids), "released": settled, "skipped": skipped}
