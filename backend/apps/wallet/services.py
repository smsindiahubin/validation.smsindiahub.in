import logging
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.wallet.models import (
    PaymentMode,
    RechargeRequest,
    RechargeStatus,
    TransactionType,
    Wallet,
    WalletTransaction,
)
from common.exceptions import (
    DuplicateTransactionException,
    InsufficientBalanceException,
    InvalidTransactionStateException,
    WalletLockedException,
)

logger = logging.getLogger(__name__)


class WalletService:
    """
    High-concurrency, ACID-compliant financial service for prepaid wallet and immutable ledger.
    Enforces row-level locking (select_for_update), strict idempotency, and non-negative balances.
    """

    @classmethod
    def get_or_create_wallet(cls, tenant) -> Wallet:
        wallet, _ = Wallet.objects.get_or_create(
            tenant=tenant,
            defaults={"balance_paise": 0, "reserved_paise": 0, "currency": "INR"},
        )
        return wallet

    @classmethod
    @transaction.atomic
    def credit_wallet(
        cls,
        tenant,
        amount_paise: int,
        reference_id: str,
        reference_type: str = "CREDIT",
        actor=None,
        description: str = "",
        metadata: dict = None,
    ) -> WalletTransaction:
        if amount_paise <= 0:
            raise InvalidTransactionStateException("Credit amount must be strictly greater than zero.")

        cls.get_or_create_wallet(tenant)
        wallet = Wallet.objects.select_for_update().get(tenant=tenant)

        if wallet.is_locked:
            raise WalletLockedException("Cannot credit a locked wallet.")

        # Enforce idempotency: prevent duplicate credit
        existing_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.CREDIT,
        ).first()
        if existing_tx:
            raise DuplicateTransactionException(
                f"Credit transaction with reference '{reference_id}' already exists."
            )

        wallet.balance_paise += amount_paise
        wallet.save(update_fields=["balance_paise", "updated_at"])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            tenant=tenant,
            transaction_type=TransactionType.CREDIT,
            amount_paise=amount_paise,
            balance_after_paise=wallet.balance_paise,
            reserved_after_paise=wallet.reserved_paise,
            reference_id=reference_id,
            reference_type=reference_type,
            actor=actor,
            description=description,
            metadata=metadata or {},
        )
        logger.info(
            "Credited %d paise to tenant %s (new bal: %s INR, ref: %s)",
            amount_paise,
            tenant.name,
            wallet.balance_inr,
            reference_id,
        )
        from common.notifications import send_wallet_transaction_email

        bal_after = wallet.balance_paise
        transaction.on_commit(
            lambda: send_wallet_transaction_email(
                tenant=tenant,
                tx_type="CREDIT",
                amount_paise=amount_paise,
                balance_after_paise=bal_after,
                reference_id=reference_id,
                description=description,
            )
        )
        return tx

    @classmethod
    @transaction.atomic
    def reserve_funds(
        cls,
        tenant,
        amount_paise: int,
        reference_id: str,
        reference_type: str = "OTP_ATTEMPT",
        actor=None,
        description: str = "",
        metadata: dict = None,
    ) -> WalletTransaction:
        if amount_paise <= 0:
            raise InvalidTransactionStateException("Reservation amount must be strictly greater than zero.")

        cls.get_or_create_wallet(tenant)
        wallet = Wallet.objects.select_for_update().get(tenant=tenant)

        if wallet.is_locked:
            raise WalletLockedException("Cannot reserve funds on a locked wallet.")

        # Enforce idempotency: duplicate reservation with same reference ID is rejected
        if WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.RESERVATION,
        ).exists():
            raise DuplicateTransactionException(
                f"Reservation with reference '{reference_id}' already exists."
            )

        available_paise = wallet.balance_paise - wallet.reserved_paise
        if available_paise < amount_paise:
            raise InsufficientBalanceException(
                f"Insufficient wallet balance. Required: {amount_paise / 100:.2f} INR, "
                f"Available: {available_paise / 100:.2f} INR."
            )

        wallet.reserved_paise += amount_paise
        wallet.save(update_fields=["reserved_paise", "updated_at"])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            tenant=tenant,
            transaction_type=TransactionType.RESERVATION,
            amount_paise=amount_paise,
            balance_after_paise=wallet.balance_paise,
            reserved_after_paise=wallet.reserved_paise,
            reference_id=reference_id,
            reference_type=reference_type,
            actor=actor,
            description=description,
            metadata=metadata or {},
        )
        logger.info(
            "Reserved %d paise for tenant %s (ref: %s, avail: %s INR)",
            amount_paise,
            tenant.name,
            reference_id,
            wallet.available_inr,
        )
        return tx

    @classmethod
    @transaction.atomic
    def capture_reservation(
        cls,
        tenant,
        amount_paise: int,
        reference_id: str,
        reference_type: str = "OTP_ATTEMPT",
        actor=None,
        description: str = "",
        metadata: dict = None,
    ) -> WalletTransaction:
        wallet = Wallet.objects.select_for_update().get(tenant=tenant)

        if wallet.is_locked:
            raise WalletLockedException("Cannot capture funds on a locked wallet.")

        # Enforce idempotency: cannot capture twice
        if WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.CAPTURE,
        ).exists():
            raise DuplicateTransactionException(
                f"Capture with reference '{reference_id}' has already been processed."
            )

        # Verify prior reservation exists
        reservation_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.RESERVATION,
        ).first()
        if not reservation_tx:
            raise InvalidTransactionStateException(
                f"Cannot capture without an active prior reservation for reference '{reference_id}'."
            )

        # Check if already released
        if WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.RELEASE,
        ).exists():
            raise InvalidTransactionStateException(
                f"Cannot capture a reservation that has already been released (ref: '{reference_id}')."
            )

        if wallet.reserved_paise < amount_paise or wallet.balance_paise < amount_paise:
            raise InvalidTransactionStateException(
                f"Wallet state inconsistent for capture of {amount_paise} paise. "
                f"Balance: {wallet.balance_paise}, Reserved: {wallet.reserved_paise}."
            )

        balance_before_paise = wallet.balance_paise
        wallet.reserved_paise -= amount_paise
        wallet.balance_paise -= amount_paise
        wallet.save(update_fields=["balance_paise", "reserved_paise", "updated_at"])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            tenant=tenant,
            transaction_type=TransactionType.CAPTURE,
            amount_paise=amount_paise,
            balance_after_paise=wallet.balance_paise,
            reserved_after_paise=wallet.reserved_paise,
            reference_id=reference_id,
            reference_type=reference_type,
            actor=actor,
            description=description,
            metadata=metadata or {},
        )
        logger.info(
            "Captured %d paise from tenant %s (new bal: %s INR, ref: %s)",
            amount_paise,
            tenant.name,
            wallet.balance_inr,
            reference_id,
        )
        if wallet.low_balance_alert_enabled and wallet.is_low_balance:
            from common.notifications import send_low_balance_alert_email

            wallet_id = wallet.id
            crossed_threshold = balance_before_paise > wallet.low_balance_alert_threshold_paise
            transaction.on_commit(
                lambda: send_low_balance_alert_email(
                    wallet=Wallet.objects.select_related("tenant").get(id=wallet_id),
                    force=crossed_threshold,
                )
            )
        return tx

    @classmethod
    @transaction.atomic
    def release_reservation(
        cls,
        tenant,
        amount_paise: int,
        reference_id: str,
        reference_type: str = "OTP_ATTEMPT",
        actor=None,
        description: str = "",
        metadata: dict = None,
    ) -> WalletTransaction:
        wallet = Wallet.objects.select_for_update().get(tenant=tenant)

        # Enforce idempotency: cannot release twice
        if WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.RELEASE,
        ).exists():
            raise DuplicateTransactionException(
                f"Release with reference '{reference_id}' has already been processed."
            )

        # Verify prior reservation exists
        reservation_tx = WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.RESERVATION,
        ).first()
        if not reservation_tx:
            raise InvalidTransactionStateException(
                f"Cannot release without an active prior reservation for reference '{reference_id}'."
            )

        # Check if already captured
        if WalletTransaction.objects.filter(
            wallet=wallet,
            reference_id=reference_id,
            transaction_type=TransactionType.CAPTURE,
        ).exists():
            raise InvalidTransactionStateException(
                f"Cannot release a reservation that has already been captured (ref: '{reference_id}')."
            )

        if wallet.reserved_paise < amount_paise:
            raise InvalidTransactionStateException(
                f"Reserved balance ({wallet.reserved_paise}p) is less than release amount ({amount_paise}p)."
            )

        wallet.reserved_paise -= amount_paise
        wallet.save(update_fields=["reserved_paise", "updated_at"])

        tx = WalletTransaction.objects.create(
            wallet=wallet,
            tenant=tenant,
            transaction_type=TransactionType.RELEASE,
            amount_paise=amount_paise,
            balance_after_paise=wallet.balance_paise,
            reserved_after_paise=wallet.reserved_paise,
            reference_id=reference_id,
            reference_type=reference_type,
            actor=actor,
            description=description,
            metadata=metadata or {},
        )
        logger.info(
            "Released %d paise for tenant %s (new res: %s INR, ref: %s)",
            amount_paise,
            tenant.name,
            wallet.reserved_inr,
            reference_id,
        )
        return tx

    @classmethod
    @transaction.atomic
    def approve_recharge(
        cls,
        recharge_id,
        admin_user,
        review_notes: str = "",
    ) -> RechargeRequest:
        recharge = RechargeRequest.objects.select_for_update().get(id=recharge_id)

        if recharge.status != RechargeStatus.PENDING:
            raise InvalidTransactionStateException(
                f"Recharge request {recharge_id} is in status '{recharge.status}' and cannot be approved."
            )

        recharge.status = RechargeStatus.APPROVED
        recharge.reviewed_by = admin_user
        recharge.reviewed_at = timezone.now()
        recharge.review_notes = review_notes
        recharge.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"])

        cls.credit_wallet(
            tenant=recharge.tenant,
            amount_paise=recharge.amount_paise,
            reference_id=f"RECHARGE:{recharge.id}",
            reference_type="RECHARGE",
            actor=admin_user,
            description=f"Manual recharge approved (UTR: {recharge.payment_reference_utr})",
            metadata={"recharge_request_id": str(recharge.id), "utr": recharge.payment_reference_utr},
        )
        return recharge

    @classmethod
    @transaction.atomic
    def reject_recharge(
        cls,
        recharge_id,
        admin_user,
        review_notes: str = "",
    ) -> RechargeRequest:
        recharge = RechargeRequest.objects.select_for_update().get(id=recharge_id)

        if recharge.status != RechargeStatus.PENDING:
            raise InvalidTransactionStateException(
                f"Recharge request {recharge_id} is in status '{recharge.status}' and cannot be rejected."
            )

        recharge.status = RechargeStatus.REJECTED
        recharge.reviewed_by = admin_user
        recharge.reviewed_at = timezone.now()
        recharge.review_notes = review_notes
        recharge.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_notes", "updated_at"])
        return recharge

    @classmethod
    def reconcile_wallet(cls, tenant) -> dict:
        """
        Reconciliation audit comparing the wallet balance and reserved projections
        against the mathematical sum of the immutable append-only ledger entries.
        """
        wallet = cls.get_or_create_wallet(tenant)

        # Sum ledger entries
        totals = (
            WalletTransaction.objects.filter(wallet=wallet)
            .values("transaction_type")
            .annotate(total=Sum("amount_paise"))
        )
        type_totals = {item["transaction_type"]: item["total"] for item in totals}

        credits = type_totals.get(TransactionType.CREDIT, 0)
        captures = type_totals.get(TransactionType.CAPTURE, 0)
        debits = type_totals.get(TransactionType.DEBIT, 0)
        reversals = type_totals.get(TransactionType.REVERSAL, 0)
        reservations = type_totals.get(TransactionType.RESERVATION, 0)
        releases = type_totals.get(TransactionType.RELEASE, 0)

        expected_balance = credits - captures - debits + reversals
        expected_reserved = reservations - captures - releases

        balance_discrepancy = wallet.balance_paise - expected_balance
        reserved_discrepancy = wallet.reserved_paise - expected_reserved

        is_valid = (balance_discrepancy == 0) and (reserved_discrepancy == 0)

        if not is_valid:
            logger.error(
                "CRITICAL: Wallet reconciliation mismatch for tenant %s! "
                "Bal Discrepancy: %d, Res Discrepancy: %d",
                tenant.name,
                balance_discrepancy,
                reserved_discrepancy,
            )

        return {
            "tenant_id": str(tenant.id),
            "is_valid": is_valid,
            "current_balance_paise": wallet.balance_paise,
            "expected_balance_paise": expected_balance,
            "balance_discrepancy_paise": balance_discrepancy,
            "current_reserved_paise": wallet.reserved_paise,
            "expected_reserved_paise": expected_reserved,
            "reserved_discrepancy_paise": reserved_discrepancy,
        }
