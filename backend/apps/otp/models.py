import uuid
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.pricing.models import ChannelType


class OtpStatus(models.TextChoices):
    CREATED = "CREATED", "Created"
    QUEUED = "QUEUED", "Queued for Dispatch"
    AWAITING_PROVIDER_RESULT = "AWAITING_PROVIDER_RESULT", "Awaiting Provider Result"
    ACTIVE = "ACTIVE", "Active / Verifiable"
    VERIFIED = "VERIFIED", "Verified Successfully"
    LOCKED = "LOCKED", "Locked (Max Attempts Exceeded)"
    EXPIRED = "EXPIRED", "Expired"
    REJECTED = "REJECTED", "Rejected by Provider"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED", "Reconciliation Required"


class OtpPolicy(models.Model):
    """
    Tenant-level configurable OTP security policy.
    Enforces safe bounds for code length, validity TTL, attempt limits, and cooldown.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="otp_policies",
        db_index=True,
    )
    name = models.CharField(max_length=100, default="Default Policy")
    version = models.PositiveIntegerField(
        default=1,
        help_text="Monotonically increasing policy schema version",
    )
    otp_length = models.PositiveSmallIntegerField(
        default=6,
        choices=[(4, "4 Digits"), (6, "6 Digits"), (8, "8 Digits")],
    )
    alphabet = models.CharField(
        max_length=20,
        default="NUMERIC",
        choices=[("NUMERIC", "Numeric (0-9)"), ("ALPHANUMERIC", "Alphanumeric (A-Z, 0-9)")],
    )
    generation_rule = models.CharField(
        max_length=32,
        default="NUMERIC_STANDARD",
        choices=[
            ("NUMERIC_STANDARD", "Numeric (0-9)"),
            ("ALPHANUMERIC_STANDARD", "Alphanumeric (A-Z, 0-9)"),
            ("ALPHANUMERIC_NO_AMBIGUOUS", "Alphanumeric (Excluding 0, O, 1, I, l)"),
        ],
    )
    ttl_seconds = models.PositiveIntegerField(
        default=300,
        help_text="Validity period in seconds once activated (min 30s, max 900s)",
    )
    max_attempts = models.PositiveSmallIntegerField(
        default=3,
        help_text="Maximum incorrect verification attempts before locking (min 1, max 10)",
    )
    cooldown_seconds = models.PositiveIntegerField(
        default=60,
        help_text="Minimum cooldown interval in seconds before resend allowed (min 15s, max 300s)",
    )
    resend_limit = models.PositiveSmallIntegerField(
        default=3,
        help_text="Maximum resend operations allowed per verification session (1-5)",
    )
    fallback_otp_action = models.CharField(
        max_length=20,
        default="REGENERATE",
        choices=[("REGENERATE", "Regenerate New Code"), ("REUSE", "Reuse Same Code")],
        help_text="Action on channel fallback: REUSE preserves same code via AES-256-GCM; REGENERATE issues new code",
    )
    resend_otp_action = models.CharField(
        max_length=20,
        default="REGENERATE",
        choices=[("REGENERATE", "Regenerate New Code"), ("REUSE", "Reuse Same Code")],
        help_text="Action on manual resend: REUSE preserves same code; REGENERATE issues new code",
    )
    max_recipient_requests_per_window = models.PositiveIntegerField(
        default=5,
        help_text="Max requests to same recipient in sliding window (1-20)",
    )
    recipient_window_seconds = models.PositiveIntegerField(
        default=3600,
        help_text="Sliding window duration in seconds (default: 3600s = 1 hour)",
    )
    max_daily_requests_per_recipient = models.PositiveIntegerField(
        default=10,
        help_text="Max requests to same recipient per 24 hours (1-50)",
    )
    allowed_channels = models.JSONField(
        default=list,
        blank=True,
        help_text="Enabled delivery channels: SMS, WHATSAPP, VOICE, EMAIL",
    )
    primary_channel = models.CharField(
        max_length=20,
        choices=ChannelType.choices,
        default=ChannelType.SMS,
        help_text="Default primary channel for OTP delivery when caller does not override it.",
    )
    fallback_channels = models.JSONField(
        default=list,
        blank=True,
        help_text="Ordered list of fallback channels to try if primary fails (e.g. ['WHATSAPP', 'VOICE', 'EMAIL']).",
    )
    max_queue_age_seconds = models.PositiveIntegerField(
        default=60,
        help_text="Maximum age in queue before automatic expiry/cancellation",
    )
    is_default = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "OTP Policy"
        verbose_name_plural = "OTP Policies"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant"],
                condition=Q(is_default=True),
                name="uniq_default_otp_policy_per_tenant",
            )
        ]

    def clean(self):
        super().clean()
        if not (30 <= self.ttl_seconds <= 900):
            raise ValidationError({"ttl_seconds": "TTL must be between 30 and 900 seconds."})
        if not (1 <= self.max_attempts <= 10):
            raise ValidationError({"max_attempts": "Max attempts must be between 1 and 10."})
        if not (15 <= self.cooldown_seconds <= 300):
            raise ValidationError({"cooldown_seconds": "Cooldown must be between 15 and 300 seconds."})
        if not (1 <= self.resend_limit <= 5):
            raise ValidationError({"resend_limit": "Resend limit must be between 1 and 5."})
        if not (1 <= self.max_recipient_requests_per_window <= 20):
            raise ValidationError(
                {"max_recipient_requests_per_window": "Window requests limit must be between 1 and 20."}
            )
        if not (1 <= self.max_daily_requests_per_recipient <= 50):
            raise ValidationError(
                {"max_daily_requests_per_recipient": "Daily requests limit must be between 1 and 50."}
            )
        if self.max_recipient_requests_per_window > self.max_daily_requests_per_recipient:
            raise ValidationError(
                {"max_recipient_requests_per_window": "Window request limit cannot exceed daily recipient limit."}
            )
        if self.otp_length == 4 and self.max_attempts > 5:
            raise ValidationError(
                {"max_attempts": "4-digit OTPs cannot permit more than 5 verification attempts for entropy protection."}
            )
        if self.alphabet == "ALPHANUMERIC" and "VOICE" in (self.allowed_channels or []):
            raise ValidationError(
                {"alphabet": "Voice channel does not support alphanumeric OTP alphabet."}
            )

    def to_snapshot(self) -> dict:
        return {
            "policy_id": str(self.id),
            "version": self.version,
            "name": self.name,
            "otp_length": self.otp_length,
            "alphabet": self.alphabet,
            "generation_rule": self.generation_rule,
            "ttl_seconds": self.ttl_seconds,
            "max_attempts": self.max_attempts,
            "cooldown_seconds": self.cooldown_seconds,
            "resend_limit": self.resend_limit,
            "fallback_otp_action": self.fallback_otp_action,
            "resend_otp_action": self.resend_otp_action,
            "max_recipient_requests_per_window": self.max_recipient_requests_per_window,
            "recipient_window_seconds": self.recipient_window_seconds,
            "max_daily_requests_per_recipient": self.max_daily_requests_per_recipient,
            "allowed_channels": self.allowed_channels or ["SMS"],
            "primary_channel": self.primary_channel or ChannelType.SMS,
            "fallback_channels": self.fallback_channels or [],
            "max_queue_age_seconds": self.max_queue_age_seconds,
        }

    def __str__(self):
        return f"{self.tenant.name} - {self.name} ({self.otp_length} digits, {self.ttl_seconds}s TTL)"


class OtpRequest(models.Model):
    """
    Central authoritative OTP verification request.
    Stores only the keyed HMAC digest of the generated code (never plaintext).
    PostgreSQL is the single source of truth for verification state.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.PROTECT,
        related_name="otp_requests",
        db_index=True,
    )
    application = models.ForeignKey(
        "applications.Application",
        on_delete=models.PROTECT,
        related_name="otp_requests",
    )
    channel = models.CharField(
        max_length=20,
        choices=ChannelType.choices,
        default=ChannelType.SMS,
        db_index=True,
    )
    recipient = models.CharField(
        max_length=128,
        db_index=True,
        help_text="E.164 phone or email recipient destination",
    )
    hashed_otp = models.CharField(
        max_length=128,
        help_text="Keyed HMAC-SHA256 digest of raw OTP (Never store plaintext!)",
    )
    otp_length = models.PositiveSmallIntegerField(default=6)
    status = models.CharField(
        max_length=30,
        choices=OtpStatus.choices,
        default=OtpStatus.CREATED,
        db_index=True,
    )
    attempts_count = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    resend_count = models.PositiveSmallIntegerField(
        default=0,
        help_text="Number of resends/fallbacks performed on this session",
    )
    ttl_seconds = models.PositiveIntegerField(default=300)
    max_queue_age_seconds = models.PositiveIntegerField(default=60)
    encrypted_otp_material = models.BinaryField(
        null=True,
        blank=True,
        help_text="AES-256-GCM encrypted payload for transient reuse (nullified on terminal state)",
    )

    # Validity lifecycle timestamps
    activated_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Timestamp when delivery was confirmed accepted by provider; starts customer-visible TTL countdown",
    )
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Absolute deadline for verification (activated_at + ttl_seconds)",
    )
    verified_at = models.DateTimeField(null=True, blank=True)

    # Identifiers & audit
    idempotency_key = models.CharField(max_length=128, blank=True, db_index=True)
    reference_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Client correlation reference ID",
    )
    policy_snapshot = models.JSONField(
        default=dict,
        help_text="Immutable snapshot of policy settings captured at request creation",
    )
    applied_price_snapshot = models.ForeignKey(
        "pricing.AppliedPriceSnapshot",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="otp_requests",
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "OTP Request"
        verbose_name_plural = "OTP Requests"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "idempotency_key"],
                condition=Q(idempotency_key__isnull=False) & ~Q(idempotency_key=""),
                name="uniq_tenant_otp_idempotency",
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "recipient", "created_at"]),
            models.Index(fields=["tenant", "created_at"]),
            models.Index(fields=["tenant", "channel", "created_at"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    @property
    def is_active(self) -> bool:
        if self.status != OtpStatus.ACTIVE:
            return False
        if self.expires_at and timezone.now() >= self.expires_at:
            return False
        return True

    @property
    def is_expired(self) -> bool:
        if self.status == OtpStatus.EXPIRED:
            return True
        if self.expires_at and timezone.now() >= self.expires_at:
            return True
        return False

    def __str__(self):
        return f"OtpRequest({self.id}): {self.recipient} [{self.status}]"
