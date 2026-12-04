import uuid
from django.db import models
from django.utils import timezone
from common.models import TimeStampedModel


class VerificationStatus(models.TextChoices):
    CREATED = "CREATED", "Created"
    WAITING_FOR_CALL = "WAITING_FOR_CALL", "Waiting for Call"
    CALL_RECEIVED = "CALL_RECEIVED", "Call Received"
    VERIFIED = "VERIFIED", "Verified"
    FAILED = "FAILED", "Failed"
    EXPIRED = "EXPIRED", "Expired"
    REJECTED = "REJECTED", "Rejected"
    RECONCILIATION_REQUIRED = "RECONCILIATION_REQUIRED", "Reconciliation Required"


class MissedCallNumber(TimeStampedModel):
    """
    Telephone number inventory for Missed Call Verification.
    Each customer tenant is assigned their own dedicated verification number.
    One number cannot be assigned to multiple active customers simultaneously.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone_number = models.CharField(
        max_length=32,
        unique=True,
        db_index=True,
        help_text="Normalized international format (e.g. +918012345678 or 918012345678)",
    )
    provider_name = models.CharField(max_length=64, default="SMSINDIAHUB", db_index=True)
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text="Designates whether this number is active and ready to accept calls.",
    )
    assigned_tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="missed_call_numbers",
        help_text="Customer organization assigned to this dedicated verification number.",
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    assignment_notes = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Missed Call Verification Number"
        verbose_name_plural = "Missed Call Verification Numbers"
        indexes = [
            models.Index(fields=["assigned_tenant", "is_active"]),
        ]

    def __str__(self):
        tenant_str = self.assigned_tenant.name if self.assigned_tenant else "Unassigned"
        return f"{self.phone_number} ({tenant_str}) - {'ACTIVE' if self.is_active else 'INACTIVE'}"

    @property
    def display_status(self) -> str:
        if not self.is_active:
            return "Inactive"
        return "Active" if self.assigned_tenant else "Available"


class MissedCallVerificationRequest(TimeStampedModel):
    """
    Missed Call Verification Request.
    Initiated by a customer application to verify an end-user mobile number via inbound call.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="missed_call_requests",
        db_index=True,
    )
    recipient_phone = models.CharField(
        max_length=32,
        db_index=True,
        help_text="The end-user mobile number to be verified.",
    )
    customer_reference_id = models.CharField(
        max_length=128,
        blank=True,
        db_index=True,
        help_text="Optional client-supplied reference tracking identifier.",
    )
    assigned_number = models.ForeignKey(
        MissedCallNumber,
        on_delete=models.PROTECT,
        related_name="verification_requests",
        help_text="The dedicated number the end user must call.",
    )
    status = models.CharField(
        max_length=32,
        choices=VerificationStatus.choices,
        default=VerificationStatus.WAITING_FOR_CALL,
        db_index=True,
    )
    validity_seconds = models.PositiveIntegerField(
        default=300,
        help_text="Validity window in seconds during which the call must be received.",
    )
    expires_at = models.DateTimeField(db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    # Inbound call diagnostics
    caller_number = models.CharField(max_length=32, null=True, blank=True)
    call_duration = models.PositiveIntegerField(null=True, blank=True)
    provider_call_id = models.CharField(max_length=128, null=True, blank=True, db_index=True)
    failure_reason = models.TextField(blank=True)
    idempotency_key = models.CharField(max_length=128, null=True, blank=True, db_index=True)

    class Meta:
        verbose_name = "Missed Call Verification Request"
        verbose_name_plural = "Missed Call Verification Requests"
        indexes = [
            models.Index(fields=["tenant", "recipient_phone", "status"]),
            models.Index(fields=["assigned_number", "status", "expires_at"]),
        ]

    def __str__(self):
        return f"Req {self.id} | {self.recipient_phone} -> {self.status}"

    @property
    def is_expired(self) -> bool:
        if self.status in [VerificationStatus.VERIFIED, VerificationStatus.FAILED, VerificationStatus.REJECTED]:
            return False
        return timezone.now() > self.expires_at

    @property
    def simple_status_label(self) -> str:
        mapping = {
            VerificationStatus.CREATED: "Waiting for call",
            VerificationStatus.WAITING_FOR_CALL: "Waiting for call",
            VerificationStatus.CALL_RECEIVED: "Call received",
            VerificationStatus.VERIFIED: "Verified",
            VerificationStatus.FAILED: "Verification failed",
            VerificationStatus.EXPIRED: "Expired",
            VerificationStatus.REJECTED: "Rejected",
            VerificationStatus.RECONCILIATION_REQUIRED: "Checking status",
        }
        return mapping.get(self.status, self.status)


class InboundCallEvent(TimeStampedModel):
    """
    Audit ledger of all inbound call webhooks received from telephony providers.
    Enforces replay protection and provides verifiable traceability.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    called_number = models.CharField(max_length=32, db_index=True)
    caller_number = models.CharField(max_length=32, db_index=True)
    provider_call_id = models.CharField(max_length=128, unique=True, db_index=True)
    provider_name = models.CharField(max_length=64, default="SMSINDIAHUB", db_index=True)
    call_status = models.CharField(max_length=32, blank=True)
    call_duration = models.PositiveIntegerField(default=0)
    raw_payload = models.JSONField(default=dict)
    is_processed = models.BooleanField(default=False, db_index=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    verification_request = models.ForeignKey(
        MissedCallVerificationRequest,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="call_events",
    )

    class Meta:
        verbose_name = "Inbound Call Event"
        verbose_name_plural = "Inbound Call Events"
        indexes = [
            models.Index(fields=["called_number", "caller_number", "is_processed"]),
        ]

    def __str__(self):
        return f"CallEvent {self.provider_call_id}: {self.caller_number} -> {self.called_number}"
