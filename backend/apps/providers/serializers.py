import re
from rest_framework import serializers
from apps.providers.models import (
    EmailProviderType,
    TenantEmailConfig,
    TenantVoiceConfig,
    TenantWhatsAppConfig,
)
from common.webhook_security import validate_safe_external_hostname


def _strip_crlf(value: str) -> str:
    return re.sub(r"[\r\n]+", " ", str(value or "")).strip()


class TenantEmailConfigSerializer(serializers.ModelSerializer):
    """
    Serializer for tenant-owned multi-provider Email OTP configuration.
    Supports SendGrid, Zoho ZeptoMail, Brevo, Resend, Mailchimp Transactional (Mandrill),
    Gmail (App Password SMTP), and Amazon SES / Custom SMTP.
    """

    masked_key = serializers.CharField(source="masked_api_key", read_only=True)
    has_api_key = serializers.SerializerMethodField()
    saved_providers = serializers.SerializerMethodField()
    api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        help_text="Provider API key, Send Mail token, Google App Password, or SMTP password.",
    )

    class Meta:
        model = TenantEmailConfig
        fields = [
            "id",
            "provider_name",
            "api_key",
            "masked_key",
            "has_api_key",
            "from_email",
            "from_name",
            "template_name",
            "template_id",
            "subject",
            "contact_number",
            "reply_to_email",
            "provider_region",
            "smtp_host",
            "smtp_port",
            "smtp_username",
            "smtp_use_tls",
            "saved_providers",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "masked_key", "has_api_key", "saved_providers", "created_at", "updated_at"]

    def get_has_api_key(self, obj) -> bool:
        masked = obj.get_masked_provider_secret(obj.provider_name)
        legacy_val = (obj.api_key or "").strip()
        return bool(masked and "mock_initial_key" not in legacy_val)

    def get_saved_providers(self, obj) -> dict:
        profiles = dict(obj.provider_profiles or {})
        out = {}
        active_prov = (obj.provider_name or EmailProviderType.SENDGRID).strip().upper()
        for prov in EmailProviderType.values:
            entry = dict(profiles.get(prov) or {})
            masked = entry.get("masked_key") or (obj.get_masked_provider_secret(prov) if prov == active_prov else "")
            if prov == active_prov and not entry:
                out[prov] = {
                    "configured": bool(masked and "mock_initial_key" not in (obj.api_key or "")),
                    "masked_key": masked,
                    "from_email": obj.from_email or "",
                    "from_name": obj.from_name or "SMSIndiaHub Auth",
                    "template_name": obj.template_name or "",
                    "template_id": obj.template_id or "",
                    "subject": obj.subject or "",
                    "contact_number": obj.contact_number or "",
                    "reply_to_email": obj.reply_to_email or "",
                    "provider_region": obj.provider_region or "in",
                    "smtp_host": obj.smtp_host or ("smtp.gmail.com" if prov == EmailProviderType.GMAIL else ""),
                    "smtp_port": obj.smtp_port or 587,
                    "smtp_username": obj.smtp_username or "",
                    "smtp_use_tls": obj.smtp_use_tls if obj.smtp_use_tls is not None else True,
                }
            else:
                out[prov] = {
                    "configured": bool(masked),
                    "masked_key": masked,
                    "from_email": entry.get("from_email", ""),
                    "from_name": entry.get("from_name", "SMSIndiaHub Auth"),
                    "template_name": entry.get("template_name", ""),
                    "template_id": entry.get("template_id", ""),
                    "subject": entry.get("subject", ""),
                    "contact_number": entry.get("contact_number", ""),
                    "reply_to_email": entry.get("reply_to_email", ""),
                    "provider_region": entry.get("provider_region", "in"),
                    "smtp_host": entry.get("smtp_host", "smtp.gmail.com" if prov == EmailProviderType.GMAIL else ""),
                    "smtp_port": entry.get("smtp_port", 587),
                    "smtp_username": entry.get("smtp_username", ""),
                    "smtp_use_tls": entry.get("smtp_use_tls", True),
                }
        return out

    def validate_provider_name(self, value: str) -> str:
        clean = (value or EmailProviderType.SENDGRID).strip().upper()
        if clean not in EmailProviderType.values:
            raise serializers.ValidationError(
                f"Unsupported email provider '{value}'. Choose one of: {', '.join(EmailProviderType.values)}."
            )
        return clean

    def validate_from_email(self, value: str) -> str:
        clean = _strip_crlf(value).lower()
        if "@" not in clean or "." not in clean:
            raise serializers.ValidationError("Please provide a valid sender email address.")
        return clean

    def validate_reply_to_email(self, value):
        if value in (None, ""):
            return ""
        clean = _strip_crlf(value).lower()
        if "@" not in clean or "." not in clean:
            raise serializers.ValidationError("Please provide a valid Reply-To email address.")
        return clean

    def validate_provider_region(self, value: str) -> str:
        clean = (value or "in").strip().lower()
        if clean not in ("in", "com"):
            raise serializers.ValidationError("Region must be 'in' (India) or 'com' (Global).")
        return clean

    def validate_smtp_port(self, value: int) -> int:
        if not (1 <= int(value or 587) <= 65535):
            raise serializers.ValidationError("SMTP port must be between 1 and 65535.")
        return int(value)

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        provider = attrs.get(
            "provider_name",
            getattr(instance, "provider_name", EmailProviderType.SENDGRID),
        )
        provider = (provider or EmailProviderType.SENDGRID).strip().upper()
        attrs["provider_name"] = provider

        for text_field in ("from_name", "template_name", "template_id", "subject", "contact_number"):
            if text_field in attrs and attrs[text_field] is not None:
                attrs[text_field] = _strip_crlf(attrs[text_field])

        raw_key = attrs.get("api_key", "")
        if raw_key and str(raw_key).strip():
            clean_key = str(raw_key).strip()
            if provider == EmailProviderType.SENDGRID:
                if not (clean_key.startswith("SG.") or clean_key.startswith("SG_MOCK")):
                    raise serializers.ValidationError({"api_key": "SendGrid API keys must begin with 'SG.'"})
            elif provider == EmailProviderType.GMAIL:
                if "mock" not in clean_key.lower():
                    clean_key = clean_key.replace(" ", "")
                if len(clean_key) < 8:
                    raise serializers.ValidationError(
                        {"api_key": "Please enter your valid 16-character Google App Password."}
                    )
            else:
                if "mock" not in clean_key.lower() and len(clean_key) < 8:
                    raise serializers.ValidationError(
                        {"api_key": f"Please provide a valid API key / credential for {provider}."}
                    )
            attrs["api_key"] = clean_key

        if provider == EmailProviderType.GMAIL:
            attrs["smtp_host"] = "smtp.gmail.com"
            attrs["smtp_port"] = 587
            attrs["smtp_use_tls"] = True
            from_addr = attrs.get("from_email") or getattr(instance, "from_email", "")
            smtp_user = _strip_crlf(attrs.get("smtp_username") or from_addr).lower()
            attrs["smtp_username"] = smtp_user
        elif provider == EmailProviderType.CUSTOM_SMTP:
            raw_host = attrs.get("smtp_host", getattr(instance, "smtp_host", ""))
            if not (raw_host or "").strip():
                raise serializers.ValidationError(
                    {"smtp_host": "SMTP Host is required for Amazon SES / Custom SMTP (e.g. email-smtp.ap-south-1.amazonaws.com)."}
                )
            attrs["smtp_host"] = validate_safe_external_hostname(raw_host, field_name="smtp_host")
            smtp_user = _strip_crlf(attrs.get("smtp_username", getattr(instance, "smtp_username", "")))
            if not smtp_user:
                raise serializers.ValidationError({"smtp_username": "SMTP Username is required for Custom SMTP."})
            attrs["smtp_username"] = smtp_user
        else:
            if "smtp_host" in attrs and attrs["smtp_host"]:
                attrs["smtp_host"] = validate_safe_external_hostname(attrs["smtp_host"], field_name="smtp_host")

        if provider == EmailProviderType.BREVO:
            tpl_id = (attrs.get("template_id") or "").strip()
            if tpl_id and not tpl_id.isdigit():
                raise serializers.ValidationError(
                    {"template_id": "Brevo Template ID must be a numeric ID (or leave blank to send HTML body directly)."}
                )

        return attrs


class TenantWhatsAppConfigSerializer(serializers.ModelSerializer):
    """
    Serializer for tenant-owned WhatsApp Omni (omni.smsindiahub.in) configuration.
    Allows each tenant to store their own Omni API key, Phone Number ID, WABA ID,
    approved template details, and customized OTP message containing {{OTP}}.
    """

    masked_key = serializers.CharField(source="masked_api_key", read_only=True)
    is_configured = serializers.BooleanField(read_only=True)
    api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        help_text="Customer's Omni (omni.smsindiahub.in) WhatsApp API Key.",
    )

    class Meta:
        model = TenantWhatsAppConfig
        fields = [
            "id",
            "provider_name",
            "api_key",
            "masked_key",
            "is_configured",
            "phone_number_id",
            "waba_id",
            "template_name",
            "template_lang",
            "category",
            "button_type",
            "template_body",
            "api_base_url",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "provider_name", "masked_key", "is_configured", "created_at", "updated_at"]

    def validate_phone_number_id(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Phone Number ID / Sender ID is required.")
        return clean

    def validate_template_name(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Approved Template Name / ID is required.")
        return clean

    def validate_template_body(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Custom WhatsApp OTP message cannot be empty.")
        if "{{OTP}}" not in clean:
            raise serializers.ValidationError(
                "WhatsApp OTP message must contain {{OTP}} anywhere in the full message."
            )
        return clean

    def validate_api_base_url(self, value: str) -> str:
        from django.conf import settings
        from common.webhook_security import validate_safe_external_https_url

        clean = (value or "").strip().rstrip("/") or "https://omni.smsindiahub.in/v23.0"
        if clean == "https://rcspro.in/v23.0":
            clean = "https://omni.smsindiahub.in/v23.0"
        allowed_hosts = getattr(
            settings,
            "WHATSAPP_ALLOWED_HOSTS",
            {"omni.smsindiahub.in", "graph.facebook.com"},
        )
        return validate_safe_external_https_url(clean, allowed_hosts=allowed_hosts, field_name="api_base_url")


class TenantVoiceConfigSerializer(serializers.ModelSerializer):
    """
    Serializer for tenant-owned Voice OTP (IVR / TTS) call template configuration.
    Validates Caller ID / DID, Voice User ID/Token, Voice Template ID, TTS parameters, and mandatory {{OTP}} in script.
    """

    masked_key = serializers.CharField(source="masked_api_key", read_only=True)
    has_api_key = serializers.BooleanField(read_only=True)
    api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        help_text="Customer's Voice IVR userToken / API Key.",
    )

    class Meta:
        model = TenantVoiceConfig
        fields = [
            "id",
            "provider_name",
            "voice_user_id",
            "api_key",
            "masked_key",
            "has_api_key",
            "plan_id",
            "api_base_url",
            "caller_id",
            "template_name",
            "category",
            "voice_lang",
            "voice_gender",
            "speech_rate",
            "repeat_count",
            "template_body",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "provider_name",
            "api_base_url",
            "masked_key",
            "has_api_key",
            "created_at",
            "updated_at",
        ]

    def validate_caller_id(self, value: str) -> str:
        clean = value.strip().replace(" ", "").replace("-", "")
        if not clean:
            raise serializers.ValidationError("Caller ID / Virtual DID number is required.")
        return clean

    def validate_template_name(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Voice Template / IVR Flow ID is required.")
        return clean

    def validate_repeat_count(self, value: int) -> int:
        if value < 1 or value > 3:
            raise serializers.ValidationError("Repeat count must be between 1 and 3.")
        return value

    def validate_template_body(self, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise serializers.ValidationError("Voice OTP spoken script cannot be empty.")
        if "{{OTP}}" not in clean:
            raise serializers.ValidationError(
                "Voice OTP spoken script must contain {{OTP}} anywhere in the message."
            )
        return clean
