import uuid
from django.db import models

from apps.pricing.models import ChannelType


class DeliveryStatus(models.TextChoices):
    CREATED = "CREATED", "Created"
    QUEUED = "QUEUED", "Queued"
    SUBMITTING = "SUBMITTING", "Submitting"
    ACCEPTED = "ACCEPTED", "Accepted by Provider"
    REJECTED = "REJECTED", "Rejected by Provider"
    UNKNOWN = "UNKNOWN", "Outcome Unknown / Timeout"
    DELIVERED = "DELIVERED", "Delivered to Handset"
    DELIVERY_FAILED = "DELIVERY_FAILED", "Delivery Failed"


class DeliveryAttempt(models.Model):
    """
    Per-submission delivery attempt record.
    Decoupled strictly from the OTP verification lifecycle.
    Represents external provider interaction, provider IDs, and transmission receipts.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    otp_request = models.ForeignKey(
        "otp.OtpRequest",
        on_delete=models.CASCADE,
        related_name="delivery_attempts",
        db_index=True,
    )
    attempt_number = models.PositiveSmallIntegerField(default=1)
    channel = models.CharField(
        max_length=20,
        choices=ChannelType.choices,
        default=ChannelType.SMS,
    )
    provider_name = models.CharField(max_length=64, default="MOCK_SMS_PROVIDER")
    provider_reference_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Provider correlation / message reference identifier",
    )
    status = models.CharField(
        max_length=30,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.CREATED,
        db_index=True,
    )
    submitted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=64, blank=True)
    error_message = models.TextField(blank=True)
    raw_response_redacted = models.JSONField(
        default=dict,
        blank=True,
        help_text="Redacted provider response diagnostics with zero PII or credentials",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Delivery Attempt"
        verbose_name_plural = "Delivery Attempts"
        ordering = ["attempt_number", "created_at"]

    def __str__(self):
        return f"Attempt {self.attempt_number} for OTP {self.otp_request_id} [{self.status}]"


class OutboxStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Publication"
    PROCESSING = "PROCESSING", "Claimed / Processing"
    PUBLISHED = "PUBLISHED", "Published to Queue"
    COMPLETED = "COMPLETED", "Processed Successfully"
    FAILED = "FAILED", "Retryable Failure"
    DEAD_LETTER = "DEAD_LETTER", "Poison / Dead Letter"


class OutboxEvent(models.Model):
    """
    Transactional Outbox record.
    Committed in the same database transaction as OtpRequest and Wallet reservation.
    Enforces the invariant that committed requests can NEVER lose their dispatch event.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(
        max_length=64,
        default="OTP_DISPATCH",
        db_index=True,
    )
    aggregate_type = models.CharField(max_length=64, default="OtpRequest")
    aggregate_id = models.CharField(max_length=64, db_index=True)
    payload = models.JSONField(
        default=dict,
        help_text="Complete dispatch payload required for asynchronous worker execution",
    )
    status = models.CharField(
        max_length=30,
        choices=OutboxStatus.choices,
        default=OutboxStatus.PENDING,
        db_index=True,
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=5)
    claimed_at = models.DateTimeField(null=True, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Outbox Event"
        verbose_name_plural = "Outbox Events"
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self):
        return f"OutboxEvent({self.event_type}:{self.aggregate_id}) [{self.status}]"

