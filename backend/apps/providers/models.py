import base64
import uuid
from django.db import models
from common.models import TimeStampedModel


class EmailProviderType(models.TextChoices):
    SENDGRID = "SENDGRID", "SendGrid"
    ZEPTOMAIL = "ZEPTOMAIL", "Zoho ZeptoMail"
    BREVO = "BREVO", "Brevo"
    RESEND = "RESEND", "Resend"
    MANDRILL = "MANDRILL", "Mailchimp Transactional (Mandrill)"
    GMAIL = "GMAIL", "Gmail"
    CUSTOM_SMTP = "CUSTOM_SMTP", "Amazon SES / Custom SMTP"


class TenantEmailConfig(TimeStampedModel):
    """
    Per-tenant multi-provider Email OTP delivery configuration.
    Supports SendGrid, Zoho ZeptoMail, Brevo, Resend, Mailchimp Transactional (Mandrill),
    Gmail (App Password SMTP), and Amazon SES / Custom SMTP, storing per-provider
    encrypted credentials cleanly so switching active providers never loses saved keys.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="email_config",
        help_text="Tenant organization that owns these Email OTP credentials.",
    )
    provider_name = models.CharField(
        max_length=50,
        choices=EmailProviderType.choices,
        default=EmailProviderType.SENDGRID,
        db_index=True,
    )
    api_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Active provider API key / credential (or fallback for legacy configs).",
    )
    from_email = models.EmailField(
        max_length=255,
        help_text="Verified Sender Email address in the selected Email provider.",
    )
    from_name = models.CharField(
        max_length=150,
        default="SMSIndiaHub Auth",
        help_text="Sender display / user name displayed to end users.",
    )
    template_name = models.CharField(
        max_length=150,
        blank=True,
        default="SMSINDIAHUB emails",
        help_text="Registered template name.",
    )
    template_id = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Provider Template ID / Key / Slug (optional).",
    )
    subject = models.CharField(
        max_length=200,
        blank=True,
        default="",
        help_text="Optional custom email subject for OTP delivery.",
    )
    contact_number = models.CharField(
        max_length=30,
        blank=True,
        help_text="Contact / Support phone number displayed in email footer.",
    )
    reply_to_email = models.EmailField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Optional reply-to email address.",
    )
    provider_region = models.CharField(
        max_length=32,
        blank=True,
        default="in",
        help_text="Provider API region (e.g. 'in' or 'com' for Zoho ZeptoMail).",
    )
    smtp_host = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="SMTP hostname (e.g. smtp.gmail.com or email-smtp.ap-south-1.amazonaws.com).",
    )
    smtp_port = models.PositiveIntegerField(
        default=587,
        help_text="SMTP port (587 for STARTTLS, 465 for SSL).",
    )
    smtp_username = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="SMTP login username (defaults to From Email for Gmail).",
    )
    smtp_use_tls = models.BooleanField(
        default=True,
        help_text="Use STARTTLS on port 587 (or SSL when port 465).",
    )
    provider_profiles = models.JSONField(
        default=dict,
        blank=True,
        help_text="Per-provider saved template settings and AES-256-GCM encrypted secrets.",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Tenant Email Configuration"
        verbose_name_plural = "Tenant Email Configurations"

    def __str__(self):
        return f"{self.tenant.name} {self.provider_name} ({self.from_email})"

    @staticmethod
    def _mask_secret(raw_secret: str, provider: str = "SENDGRID") -> str:
        clean = (raw_secret or "").strip()
        if not clean:
            return ""
        if len(clean) <= 8:
            return f"{provider[:2]}***"
        return f"{clean[:6]}...{clean[-4:]}"

    def set_provider_secret(self, provider: str, raw_secret: str) -> None:
        from apps.otp.crypto import encrypt_otp_code

        prov = (provider or EmailProviderType.SENDGRID).strip().upper()
        clean = (raw_secret or "").strip()
        if not clean:
            return
        profiles = dict(self.provider_profiles or {})
        entry = dict(profiles.get(prov) or {})
        blob = encrypt_otp_code(clean, str(self.tenant_id), f"email_provider:{prov}")
        entry["encrypted_secret_b64"] = base64.b64encode(blob).decode("ascii")
        entry["masked_key"] = self._mask_secret(clean, prov)
        profiles[prov] = entry
        self.provider_profiles = profiles
        if prov == (self.provider_name or EmailProviderType.SENDGRID).upper():
            self.api_key = clean if prov == EmailProviderType.SENDGRID else ""

    def get_provider_secret(self, provider: str = None) -> str:
        from apps.otp.crypto import decrypt_otp_code

        prov = (provider or self.provider_name or EmailProviderType.SENDGRID).strip().upper()
        profiles = self.provider_profiles or {}
        entry = profiles.get(prov) or {}
        b64_blob = entry.get("encrypted_secret_b64") or ""
        if b64_blob:
            try:
                raw_blob = base64.b64decode(b64_blob.encode("ascii"))
                return decrypt_otp_code(raw_blob, str(self.tenant_id), f"email_provider:{prov}")
            except Exception:
                pass
        if prov == (self.provider_name or EmailProviderType.SENDGRID).upper():
            return (self.api_key or "").strip()
        return ""

    def get_masked_provider_secret(self, provider: str = None) -> str:
        prov = (provider or self.provider_name or EmailProviderType.SENDGRID).strip().upper()
        profiles = self.provider_profiles or {}
        entry = profiles.get(prov) or {}
        if entry.get("masked_key"):
            return entry["masked_key"]
        if prov == (self.provider_name or EmailProviderType.SENDGRID).upper() and self.api_key:
            return self._mask_secret(self.api_key, prov)
        return ""

    @property
    def masked_api_key(self) -> str:
        return self.get_masked_provider_secret(self.provider_name)


class TenantWhatsAppConfig(TimeStampedModel):
    """
    Per-tenant WhatsApp Business Cloud / Omni (omni.smsindiahub.in) delivery configuration.
    Allows each customer tenant to connect their own Omni API Key, Phone Number ID,
    WABA ID, approved template name, language, and custom {{OTP}} message.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="whatsapp_config",
        help_text="Tenant organization that owns these WhatsApp Omni (omni.smsindiahub.in) credentials.",
    )
    provider_name = models.CharField(max_length=50, default="OMNI_RCSPRO", db_index=True)
    api_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Customer's Omni (omni.smsindiahub.in) WhatsApp API Key.",
    )
    phone_number_id = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="WhatsApp Phone Number ID (e.g. 366495169886301).",
    )
    waba_id = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="WhatsApp Business Account ID (e.g. 2282574668978919).",
    )
    template_name = models.CharField(
        max_length=150,
        blank=True,
        default="smsindiahub_otp",
        help_text="Approved Meta / Omni template name or numeric ID.",
    )
    template_lang = models.CharField(
        max_length=20,
        default="en",
        help_text="Approved WhatsApp template language code (e.g. en, en_US, hi).",
    )
    category = models.CharField(
        max_length=32,
        default="AUTHENTICATION",
        help_text="Meta template category (AUTHENTICATION, UTILITY, OTP).",
    )
    button_type = models.CharField(
        max_length=32,
        default="COPY_CODE",
        help_text="Authentication button type (COPY_CODE or NONE).",
    )
    template_body = models.TextField(
        default="Your verification code for SMSIndiaHub is {{OTP}}. Valid for 5 minutes. Do not share this OTP with anyone.",
        help_text="Custom WhatsApp OTP message template containing {{OTP}} anywhere in the message.",
    )
    api_base_url = models.CharField(
        max_length=255,
        default="https://omni.smsindiahub.in/v23.0",
        help_text="Permanent Cloud API endpoint base URL (default: https://omni.smsindiahub.in/v23.0).",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Tenant WhatsApp Configuration"
        verbose_name_plural = "Tenant WhatsApp Configurations"

    def __str__(self):
        return f"{self.tenant.name} WhatsApp ({self.phone_number_id or 'unconfigured'})"

    @property
    def masked_api_key(self) -> str:
        if not self.api_key:
            return ""
        if len(self.api_key) <= 10:
            return f"{self.api_key[:2]}***"
        return f"{self.api_key[:6]}...{self.api_key[-4:]}"

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.phone_number_id and self.template_name)


class TenantVoiceConfig(TimeStampedModel):
    """
    Per-tenant Voice OTP (IVR / TTS) call template configuration.
    Stores outbound Caller ID, TTS language, voice profile, speech rate,
    digit repeat count, and custom spoken OTP script containing {{OTP}}.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="voice_config",
        help_text="Tenant organization that owns this Voice OTP IVR/TTS template configuration.",
    )
    provider_name = models.CharField(max_length=50, default="SMSINDIAHUB_VOICE", db_index=True)
    voice_user_id = models.CharField(
        max_length=128,
        blank=True,
        default="",
        help_text="Customer's Voice IVR userId (from voice.smsindiahub.in).",
    )
    api_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Customer's Voice IVR userToken / API key.",
    )
    plan_id = models.CharField(
        max_length=32,
        blank=True,
        default="6",
        help_text="Voice IVR planId (default: 6).",
    )
    api_base_url = models.CharField(
        max_length=255,
        default="https://voice.smsindiahub.in/vb-api/v2/broadcasting",
        help_text="Permanent Voice IVR broadcasting gateway URL.",
    )
    caller_id = models.CharField(
        max_length=32,
        default="+918047485001",
        help_text="Outbound Caller ID / Virtual DID displayed to the recipient.",
    )
    template_name = models.CharField(
        max_length=150,
        default="voice_otp_default",
        help_text="Voice OTP Template or IVR Flow ID.",
    )
    category = models.CharField(
        max_length=32,
        default="OTP",
        help_text="Voice template category (OTP, TRANSACTIONAL, ALERT).",
    )
    voice_lang = models.CharField(
        max_length=20,
        default="en-IN",
        help_text="TTS language/accent code (e.g. en-IN, hi-IN, en-US).",
    )
    voice_gender = models.CharField(
        max_length=16,
        default="FEMALE",
        help_text="TTS neural voice profile (FEMALE or MALE).",
    )
    speech_rate = models.CharField(
        max_length=16,
        default="SLOW",
        help_text="TTS spoken cadence (SLOW or NORMAL).",
    )
    repeat_count = models.PositiveSmallIntegerField(
        default=2,
        help_text="Number of times the OTP code is spoken during the call (1-3).",
    )
    template_body = models.TextField(
        default="Hello. Your SMSIndiaHub verification code is {{OTP}}. Please do not share this code with anyone.",
        help_text="Spoken TTS Voice OTP script containing {{OTP}} anywhere in the message.",
    )
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Tenant Voice OTP Configuration"
        verbose_name_plural = "Tenant Voice OTP Configurations"

    def __str__(self):
        return f"{self.tenant.name} Voice ({self.caller_id} / {self.voice_lang})"

    @property
    def masked_api_key(self) -> str:
        from common.notifications import mask_secret_value

        return mask_secret_value(self.api_key)

    @property
    def has_api_key(self) -> bool:
        return bool((self.api_key or "").strip())
