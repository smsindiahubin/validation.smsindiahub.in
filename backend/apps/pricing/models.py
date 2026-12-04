import uuid
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class ChannelType(models.TextChoices):
    SMS = "SMS", "SMS"
    WHATSAPP = "WHATSAPP", "WhatsApp"
    VOICE = "VOICE", "Voice"
    EMAIL = "EMAIL", "Email"
    MISSED_CALL = "MISSED_CALL", "Missed Call Verification"


class BillingUnit(models.TextChoices):
    PER_SUBMISSION = "PER_SUBMISSION", "Per Submission Attempt"
    PER_DELIVERY = "PER_DELIVERY", "Per Delivered Message"


class ResolutionTier(models.TextChoices):
    CUSTOMER_OVERRIDE = "CUSTOMER_OVERRIDE", "Customer Override"
    RESELLER_RATE = "RESELLER_RATE", "Reseller Rate"
    PLATFORM_DEFAULT = "PLATFORM_DEFAULT", "Platform Default"


class ServicePrice(models.Model):
    """
    Normalized, versioned pricing record.
    Supports platform defaults (tenant=None) and specific customer/reseller tenant overrides.
    All prices are stored in integer paise (1 INR = 100 paise).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="custom_prices",
        db_index=True,
        help_text="Tenant override. If null, represents the platform-wide default price.",
    )
    channel = models.CharField(max_length=20, choices=ChannelType.choices, db_index=True)
    route = models.CharField(max_length=64, default="DEFAULT", help_text="Route or category e.g. DEFAULT, TRANS, PROMO")
    currency = models.CharField(max_length=3, default="INR")
    unit = models.CharField(
        max_length=20,
        choices=BillingUnit.choices,
        default=BillingUnit.PER_SUBMISSION,
        help_text="Billing unit trigger (per attempt or per delivered)",
    )
    purchase_price_paise = models.PositiveIntegerField(
        help_text="Base cost/purchase price from provider in integer paise"
    )
    selling_price_paise = models.PositiveIntegerField(
        help_text="Customer selling price in integer paise (must be >= purchase price)"
    )
    is_active = models.BooleanField(default=True, db_index=True)
    effective_from = models.DateTimeField(default=timezone.now, db_index=True)
    effective_to = models.DateTimeField(null=True, blank=True, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_prices",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Service Price"
        verbose_name_plural = "Service Prices"
        ordering = ["-effective_from"]
        indexes = [
            models.Index(fields=["tenant", "channel", "route", "is_active"]),
            models.Index(fields=["channel", "is_active", "effective_from"]),
        ]

    def clean(self):
        super().clean()
        if self.effective_to and self.effective_from and self.effective_to <= self.effective_from:
            raise ValidationError("effective_to must be strictly later than effective_from.")
        if self.selling_price_paise < self.purchase_price_paise:
            raise ValidationError("selling_price_paise cannot be lower than purchase_price_paise.")

    def __str__(self):
        target = self.tenant.name if self.tenant else "Platform Default"
        return f"[{target}] {self.channel}:{self.route} - {self.selling_price_paise} paise"


class AppliedPriceSnapshot(models.Model):
    """
    Immutable audit snapshot of the unit price applied to an OTP verification / delivery attempt.
    Once written, records can never be updated or deleted, guaranteeing historical financial auditability.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service_price = models.ForeignKey(
        ServicePrice,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="applied_snapshots",
    )
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="applied_price_snapshots",
        db_index=True,
    )
    channel = models.CharField(max_length=20, choices=ChannelType.choices)
    route = models.CharField(max_length=64, default="DEFAULT")
    unit = models.CharField(max_length=20, choices=BillingUnit.choices, default=BillingUnit.PER_SUBMISSION)
    purchase_price_paise = models.PositiveIntegerField(help_text="Captured purchase price at time of attempt")
    selling_price_paise = models.PositiveIntegerField(help_text="Captured selling price at time of attempt")
    currency = models.CharField(max_length=3, default="INR")
    resolution_tier = models.CharField(max_length=30, choices=ResolutionTier.choices)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Applied Price Snapshot"
        verbose_name_plural = "Applied Price Snapshots"
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("AppliedPriceSnapshot records are immutable and cannot be modified.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("AppliedPriceSnapshot records are immutable and cannot be deleted.")

    def __str__(self):
        return (
            f"Snapshot {self.id}: {self.tenant.name} {self.channel} "
            f"({self.selling_price_paise}p, tier: {self.resolution_tier})"
        )
