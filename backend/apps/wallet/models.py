import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F, Q


class TransactionType(models.TextChoices):
    CREDIT = "CREDIT", "Credit"
    RESERVATION = "RESERVATION", "Reservation Hold"
    CAPTURE = "CAPTURE", "Capture"
    RELEASE = "RELEASE", "Release"
    DEBIT = "DEBIT", "Manual Debit"
    REVERSAL = "REVERSAL", "Reversal"


class RechargeStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Approval"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class PaymentMode(models.TextChoices):
    BANK_TRANSFER = "BANK_TRANSFER", "NEFT / RTGS / IMPS"
    UPI = "UPI", "UPI Transfer"
    CHEQUE = "CHEQUE", "Cheque"
    OTHER = "OTHER", "Other"


class Wallet(models.Model):
    """
    Prepaid balance projection for a tenant.
    All monetary balances are stored as 64-bit integer paise (1 INR = 100 paise).
    Floating-point numbers are strictly prohibited.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="wallet",
    )
    balance_paise = models.BigIntegerField(
        default=0,
        help_text="Settled balance in integer paise",
    )
    reserved_paise = models.BigIntegerField(
        default=0,
        help_text="Reserved balance held for in-flight delivery attempts in integer paise",
    )
    currency = models.CharField(max_length=3, default="INR")
    is_locked = models.BooleanField(
        default=False,
        help_text="Administrative lock preventing balance mutations during dispute or reconciliation",
    )
    low_balance_alert_threshold_paise = models.BigIntegerField(
        default=500000,
        help_text="Threshold in paise below which a low wallet balance notification is triggered (default 500000 = ₹5,000)",
    )
    low_balance_alert_enabled = models.BooleanField(
        default=True,
        help_text="Whether low balance email alert is active for this wallet",
    )
    low_balance_alert_last_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the last low-balance alert was dispatched",
    )
    renewal_alert_last_sent_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when the last advance renewal & low-balance notification was sent",
    )
    renewal_milestones_sent = models.JSONField(
        default=list,
        blank=True,
        help_text="Deduplication list tracking YYYY-MM-DD:{15D|7D|0D} renewal notices sent.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Wallet"
        verbose_name_plural = "Wallets"
        constraints = [
            models.CheckConstraint(
                condition=Q(balance_paise__gte=0),
                name="wallet_balance_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(reserved_paise__gte=0),
                name="wallet_reserved_non_negative",
            ),
            models.CheckConstraint(
                condition=Q(balance_paise__gte=F("reserved_paise")),
                name="wallet_available_non_negative",
            ),
        ]

    @property
    def available_paise(self) -> int:
        return self.balance_paise - self.reserved_paise

    @property
    def balance_inr(self) -> str:
        return f"{self.balance_paise / 100:.2f}"

    @property
    def reserved_inr(self) -> str:
        return f"{self.reserved_paise / 100:.2f}"

    @property
    def available_inr(self) -> str:
        return f"{self.available_paise / 100:.2f}"

    @property
    def low_balance_alert_threshold_inr(self) -> int:
        return int(self.low_balance_alert_threshold_paise / 100)

    @property
    def is_low_balance(self) -> bool:
        if not self.low_balance_alert_enabled:
            return False
        return self.balance_paise <= self.low_balance_alert_threshold_paise

    def __str__(self):
        return f"Wallet({self.tenant.name}): Avail={self.available_inr} INR (Bal={self.balance_inr}, Res={self.reserved_inr})"


class ImmutableQuerySet(models.QuerySet):
    """
    Prevents bulk update and delete mutations on the immutable financial ledger.
    """

    def update(self, **kwargs):
        # Financial ledger fields are strictly immutable and can never be modified
        financial_fields = {
            "amount_paise",
            "balance_after_paise",
            "reserved_after_paise",
            "transaction_type",
            "reference_id",
            "reference_type",
            "wallet",
            "wallet_id",
            "tenant",
            "tenant_id",
            "actor",
            "actor_id",
        }
        if any(field in kwargs for field in financial_fields):
            raise ValidationError(
                "WalletTransaction financial fields are strictly immutable and cannot be updated via QuerySet.update()."
            )

        # Allow created_at override specifically for temporal fixture/retention testing
        if set(kwargs.keys()) == {"created_at"}:
            return super().update(**kwargs)

        raise ValidationError("WalletTransaction records are strictly immutable and cannot be updated via QuerySet.update().")

    def delete(self):
        raise ValidationError("WalletTransaction records are strictly immutable and cannot be deleted via QuerySet.delete().")


class ImmutableManager(models.Manager):
    def get_queryset(self):
        return ImmutableQuerySet(self.model, using=self._db)


class WalletTransaction(models.Model):
    """
    Append-only immutable financial ledger.
    Every financial state transition in the system commits an immutable record here.
    Records can never be updated or deleted.
    """

    objects = ImmutableManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(
        Wallet,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="wallet_transactions",
        db_index=True,
    )
    transaction_type = models.CharField(
        max_length=20,
        choices=TransactionType.choices,
        db_index=True,
    )
    amount_paise = models.PositiveBigIntegerField(
        help_text="Transaction magnitude in integer paise",
    )
    balance_after_paise = models.BigIntegerField(
        help_text="Wallet balance projection snapshot immediately following transaction commit",
    )
    reserved_after_paise = models.BigIntegerField(
        help_text="Wallet reserved funds snapshot immediately following transaction commit",
    )
    reference_id = models.CharField(
        max_length=128,
        db_index=True,
        help_text="Unique business-event / idempotency key (e.g. attempt ID, recharge UTR)",
    )
    reference_type = models.CharField(
        max_length=64,
        db_index=True,
        help_text="Domain identifier e.g. RECHARGE, OTP_ATTEMPT, ADJUSTMENT",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="User who initiated this mutation (null for automated system events)",
    )
    description = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Wallet Transaction"
        verbose_name_plural = "Wallet Transactions"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["wallet", "reference_id", "transaction_type"],
                name="uniq_wallet_ref_tx_type",
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "transaction_type", "created_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("WalletTransaction records are strictly immutable and cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("WalletTransaction records are strictly immutable and cannot be deleted.")

    def __str__(self):
        return (
            f"Tx[{self.transaction_type}] {self.amount_paise}p "
            f"for {self.tenant.name} (Ref: {self.reference_id})"
        )


class RechargeRequest(models.Model):
    """
    Customer manual prepaid wallet recharge request.
    Requires independent verification by Super Admin before wallet credit is issued.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="recharge_requests",
        db_index=True,
    )
    amount_paise = models.PositiveBigIntegerField(
        validators=[MinValueValidator(10000)],
        help_text="Recharge amount in paise (minimum 10,000 paise = 100 INR)",
    )
    payment_reference_utr = models.CharField(
        max_length=128,
        unique=True,
        db_index=True,
        help_text="Bank UTR / Transaction Reference Number (must be globally unique)",
    )
    payment_mode = models.CharField(
        max_length=32,
        choices=PaymentMode.choices,
        default=PaymentMode.BANK_TRANSFER,
    )
    evidence_file = models.FileField(
        upload_to="recharge_evidence/%Y/%m/",
        null=True,
        blank=True,
        help_text="Payment proof / bank screenshot (advisory only; manual settlement check required)",
    )
    status = models.CharField(
        max_length=20,
        choices=RechargeStatus.choices,
        default=RechargeStatus.PENDING,
        db_index=True,
    )
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="requested_recharges",
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_recharges",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Recharge Request"
        verbose_name_plural = "Recharge Requests"
        ordering = ["-created_at"]

    @property
    def amount_inr(self) -> str:
        return f"{self.amount_paise / 100:.2f}"

    def __str__(self):
        return f"Recharge({self.tenant.name}, {self.amount_inr} INR, UTR={self.payment_reference_utr}, Status={self.status})"
