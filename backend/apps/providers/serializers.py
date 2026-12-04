from rest_framework import serializers
from apps.providers.models import TenantEmailConfig, TenantVoiceConfig, TenantWhatsAppConfig


class TenantEmailConfigSerializer(serializers.ModelSerializer):
    """
    Serializer for tenant-owned SendGrid configuration.
    Permits viewing and securely updating SendGrid API Key, From Email, User Name, and Contact Number.
    """

    masked_key = serializers.CharField(source="masked_api_key", read_only=True)
    has_api_key = serializers.SerializerMethodField()
    api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        help_text="SendGrid API Key (starts with SG.)",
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
            "contact_number",
            "reply_to_email",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "provider_name", "masked_key", "has_api_key", "created_at", "updated_at"]

    def get_has_api_key(self, obj) -> bool:
        val = (obj.api_key or "").strip()
        return bool(val and "mock_initial_key" not in val)

    def validate_from_email(self, value: str) -> str:
        clean = value.strip().lower()
        if "@" not in clean or "." not in clean:
            raise serializers.ValidationError("Please provide a valid sender email address.")
        return clean

    def validate_api_key(self, value: str) -> str:
        clean = value.strip()
        if clean and not (clean.startswith("SG.") or clean.startswith("SG_MOCK")):
            # SendGrid API keys typically begin with SG.
            raise serializers.ValidationError("SendGrid API keys must begin with 'SG.'")
        return clean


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
