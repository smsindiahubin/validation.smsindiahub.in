import re
import uuid
from django.core.exceptions import ValidationError
from django.db import models

from apps.pricing.models import ChannelType


class TemplateStatus(models.TextChoices):
    PENDING = "PENDING", "Pending Approval"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"


class DltTemplate(models.Model):
    """
    TRAI / DLT registered SMS & messaging templates.
    Requires registered alphabetic sender header and approved body with {#var#} placeholders.
    Tenant-isolated so customers only manage their own templates.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="dlt_templates",
        db_index=True,
    )
    template_name = models.CharField(max_length=100)
    pe_id = models.CharField(
        max_length=32,
        blank=True,
        default="",
        help_text="Principal Entity ID (19-digit corporate identifier e.g. 1001376214913784124)",
    )
    category = models.CharField(
        max_length=32,
        default="OTP",
        help_text="Template category (e.g. OTP, TRANSACTIONAL, SERVICE_IMPLICIT)",
    )
    dlt_template_id = models.CharField(
        max_length=64,
        db_index=True,
        help_text="Official TRAI / DLT Content Template Registration ID (15-20 digits)",
    )
    sender_header = models.CharField(
        max_length=128,
        help_text="Registered sender header / ID (e.g. 6-letter alphabetic IIDMTB for SMS, or channel sender ID)",
    )
    channel = models.CharField(
        max_length=20,
        choices=ChannelType.choices,
        default=ChannelType.SMS,
    )
    template_body = models.TextField(
        help_text="DLT registered template format containing variable placeholders like {#var#}",
    )
    api_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Optional provider API key configured for this service template (write-only in API responses).",
    )
    status = models.CharField(
        max_length=20,
        choices=TemplateStatus.choices,
        default=TemplateStatus.APPROVED,
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "DLT Template"
        verbose_name_plural = "DLT Templates"
        unique_together = ("tenant", "dlt_template_id")
        ordering = ["-created_at"]

    def clean(self):
        super().clean()
        if self.sender_header:
            self.sender_header = self.sender_header.strip().upper()
        if self.pe_id:
            self.pe_id = str(self.pe_id).strip()
        if self.dlt_template_id:
            self.dlt_template_id = str(self.dlt_template_id).strip()

        # Enforce 6-letter uppercase alphabetic header and numeric IDs for SMS
        if self.channel == ChannelType.SMS:
            if not self.sender_header or len(self.sender_header) != 6 or not self.sender_header.isalpha():
                raise ValidationError({
                    "sender_header": "DLT SMS sender header must be exactly 6 uppercase alphabetic characters (e.g. 'IIDMTB')."
                })
            # Validate DLT template ID format (typically 15-20 digits)
            if not re.match(r"^\d{10,24}$", str(self.dlt_template_id).strip()):
                raise ValidationError({
                    "dlt_template_id": "DLT template ID must be 10 to 24 numeric digits."
                })
            if self.pe_id and not re.match(r"^\d{10,24}$", str(self.pe_id).strip()):
                raise ValidationError({
                    "pe_id": "Principal Entity ID (PE ID) must be 10 to 24 numeric digits."
                })
        else:
            if not self.sender_header:
                self.sender_header = "SMSHUB"
            if not self.dlt_template_id:
                raise ValidationError({
                    "dlt_template_id": "Template ID is required."
                })

    def save(self, *args, **kwargs):
        if self.sender_header:
            self.sender_header = self.sender_header.strip().upper()
        if self.dlt_template_id:
            self.dlt_template_id = str(self.dlt_template_id).strip()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.template_name} ({self.sender_header} - {self.dlt_template_id})"

    @property
    def masked_api_key(self) -> str:
        from common.notifications import mask_secret_value

        return mask_secret_value(self.api_key)

    @property
    def has_api_key(self) -> bool:
        return bool((self.api_key or "").strip())
