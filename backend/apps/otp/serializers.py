import re
from rest_framework import serializers

from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.pricing.models import ChannelType


class OtpPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = OtpPolicy
        fields = [
            "id",
            "version",
            "name",
            "otp_length",
            "alphabet",
            "generation_rule",
            "ttl_seconds",
            "max_attempts",
            "cooldown_seconds",
            "resend_limit",
            "fallback_otp_action",
            "resend_otp_action",
            "max_recipient_requests_per_window",
            "recipient_window_seconds",
            "max_daily_requests_per_recipient",
            "allowed_channels",
            "primary_channel",
            "fallback_channels",
            "max_queue_age_seconds",
            "is_default",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "version", "created_at", "updated_at", "is_default"]

    def validate(self, attrs):
        instance = getattr(self, "instance", None)
        ttl = attrs.get("ttl_seconds", getattr(instance, "ttl_seconds", 300))
        max_attempts = attrs.get("max_attempts", getattr(instance, "max_attempts", 3))
        cooldown = attrs.get("cooldown_seconds", getattr(instance, "cooldown_seconds", 60))
        resend_limit = attrs.get("resend_limit", getattr(instance, "resend_limit", 3))
        primary_channel = attrs.get(
            "primary_channel",
            getattr(instance, "primary_channel", ChannelType.SMS),
        )
        fallback_channels = attrs.get(
            "fallback_channels",
            getattr(instance, "fallback_channels", []),
        )
        valid_channel_values = {c for c, _ in ChannelType.choices}
        if primary_channel and primary_channel not in valid_channel_values:
            raise serializers.ValidationError({"primary_channel": f"Invalid primary channel '{primary_channel}'."})
        if fallback_channels is not None:
            if not isinstance(fallback_channels, list):
                raise serializers.ValidationError({"fallback_channels": "fallback_channels must be a list."})
            cleaned_fallbacks = []
            for ch in fallback_channels:
                ch_upper = str(ch).strip().upper()
                if ch_upper not in valid_channel_values:
                    raise serializers.ValidationError({"fallback_channels": f"Invalid fallback channel '{ch}'."})
                if ch_upper != primary_channel and ch_upper not in cleaned_fallbacks:
                    cleaned_fallbacks.append(ch_upper)
            attrs["fallback_channels"] = cleaned_fallbacks
            # Ensure allowed_channels stays inclusive of chosen primary & fallbacks when routing is updated
            if "primary_channel" in attrs or "fallback_channels" in attrs:
                existing_allowed = list(
                    attrs.get("allowed_channels", getattr(instance, "allowed_channels", []) or [])
                )
                for req_ch in [primary_channel, *cleaned_fallbacks]:
                    if req_ch and req_ch not in existing_allowed:
                        existing_allowed.append(req_ch)
                attrs["allowed_channels"] = existing_allowed
        window_limit = attrs.get(
            "max_recipient_requests_per_window",
            getattr(instance, "max_recipient_requests_per_window", 5),
        )
        daily_limit = attrs.get(
            "max_daily_requests_per_recipient",
            getattr(instance, "max_daily_requests_per_recipient", 10),
        )
        otp_len = attrs.get("otp_length", getattr(instance, "otp_length", 6))
        alphabet = attrs.get("alphabet", getattr(instance, "alphabet", "NUMERIC"))
        allowed_channels = attrs.get("allowed_channels", getattr(instance, "allowed_channels", []))

        errors = {}
        if not (30 <= ttl <= 900):
            errors["ttl_seconds"] = "TTL validity must be between 30 and 900 seconds."
        if not (1 <= max_attempts <= 10):
            errors["max_attempts"] = "Max attempts must be between 1 and 10."
        if not (15 <= cooldown <= 300):
            errors["cooldown_seconds"] = "Cooldown must be between 15 and 300 seconds."
        if not (1 <= resend_limit <= 5):
            errors["resend_limit"] = "Resend limit must be between 1 and 5."
        if not (1 <= window_limit <= 20):
            errors["max_recipient_requests_per_window"] = "Window request limit must be between 1 and 20."
        if not (1 <= daily_limit <= 50):
            errors["max_daily_requests_per_recipient"] = "Daily request limit must be between 1 and 50."
        if window_limit > daily_limit:
            errors["max_recipient_requests_per_window"] = (
                "Window request limit cannot exceed daily recipient limit."
            )
        if otp_len == 4 and max_attempts > 5:
            errors["max_attempts"] = (
                "4-digit OTPs cannot permit more than 5 verification attempts for entropy protection."
            )
        if alphabet == "ALPHANUMERIC" and "VOICE" in allowed_channels:
            errors["alphabet"] = "Voice channel does not support alphanumeric OTP alphabet."

        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class OtpSendRequestSerializer(serializers.Serializer):
    recipient = serializers.CharField(
        max_length=128,
        help_text="Recipient mobile number in E.164 format (+91...) or email address",
    )
    channel = serializers.ChoiceField(
        choices=ChannelType.choices,
        required=False,
        allow_null=True,
        default=None,
    )
    idempotency_key = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Client-generated unique token to guarantee exactly-once processing",
    )
    reference_id = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Custom client reference / correlation identifier",
    )
    authorized_email = serializers.EmailField(
        required=False,
        allow_blank=True,
        default="",
        help_text="Optional pre-authorized email address enabling automatic Phone -> Email fallback",
    )
    template_id = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        default="",
        help_text="Optional DLT Template ID or template UUID to use for this OTP request",
    )
    auto_fallback = serializers.BooleanField(
        required=False,
        default=True,
        help_text="Automatically trigger next configured fallback channel if primary delivery fails",
    )

    def validate(self, data):
        recipient = data["recipient"].strip()
        channel = data.get("channel")

        if channel == ChannelType.EMAIL or (channel is None and "@" in recipient):
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", recipient):
                raise serializers.ValidationError({"recipient": "Invalid email format for EMAIL channel."})
            data["recipient"] = recipient.lower()
        else:
            cleaned = recipient.replace(" ", "").replace("-", "")
            if not re.match(r"^\+[1-9]\d{6,14}$", cleaned):
                raise serializers.ValidationError(
                    {"recipient": "Invalid recipient format. Must be a valid E.164 phone number starting with '+'."}
                )
            data["recipient"] = cleaned
        return data


class OtpSendResponseSerializer(serializers.ModelSerializer):
    request_id = serializers.UUIDField(source="id", read_only=True)
    masked_recipient = serializers.SerializerMethodField()

    class Meta:
        model = OtpRequest
        fields = [
            "request_id",
            "status",
            "channel",
            "masked_recipient",
            "reference_id",
            "expires_at",
            "created_at",
        ]

    def get_masked_recipient(self, obj):
        r = obj.recipient
        if "@" in r:
            parts = r.split("@")
            user_part = parts[0]
            domain_part = parts[1] if len(parts) > 1 else ""
            if len(user_part) > 2:
                masked_user = f"{user_part[0]}***{user_part[-1]}"
            else:
                masked_user = "***"
            return f"{masked_user}@{domain_part}"
        if len(r) > 6:
            return f"{r[:4]}***{r[-2:]}"
        return "***"


class OtpVerifyRequestSerializer(serializers.Serializer):
    request_id = serializers.UUIDField(help_text="Unique request ID returned from /otp/send/")
    code = serializers.CharField(
        max_length=16,
        min_length=4,
        help_text="Candidate verification code provided by the user",
    )


class OtpRequestDetailSerializer(serializers.ModelSerializer):
    request_id = serializers.UUIDField(source="id", read_only=True)
    masked_recipient = serializers.SerializerMethodField()
    delivery_attempts = serializers.SerializerMethodField()

    class Meta:
        model = OtpRequest
        fields = [
            "request_id",
            "status",
            "channel",
            "masked_recipient",
            "attempts_count",
            "max_attempts",
            "reference_id",
            "activated_at",
            "expires_at",
            "verified_at",
            "created_at",
            "delivery_attempts",
        ]

    def get_masked_recipient(self, obj):
        r = obj.recipient
        if "@" in r:
            parts = r.split("@")
            user_part = parts[0]
            domain_part = parts[1] if len(parts) > 1 else ""
            if len(user_part) > 2:
                masked_user = f"{user_part[0]}***{user_part[-1]}"
            else:
                masked_user = "***"
            return f"{masked_user}@{domain_part}"
        if len(r) > 6:
            return f"{r[:4]}***{r[-2:]}"
        return "***"

    def get_delivery_attempts(self, obj):
        return [
            {
                "attempt_number": a.attempt_number,
                "provider": a.provider_name,
                "status": a.status,
                "submitted_at": a.submitted_at,
                "accepted_at": a.accepted_at,
            }
            for a in obj.delivery_attempts.all()
        ]


class OtpFallbackRequestSerializer(serializers.Serializer):
    request_id = serializers.UUIDField(help_text="Original OTP request ID")
    target_channel = serializers.ChoiceField(
        choices=ChannelType.choices,
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        help_text="Target fallback channel (defaults to next channel configured in your Fallback Priority order)",
    )
    otp_action = serializers.ChoiceField(
        choices=["REGENERATE", "REUSE"],
        required=False,
        allow_blank=True,
        allow_null=True,
        default=None,
        help_text="Policy for OTP code (defaults to policy.fallback_otp_action)",
    )
    custom_recipient = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Optional pre-authorized recipient destination (e.g. authorized email)",
    )
    idempotency_key = serializers.CharField(
        max_length=128,
        required=False,
        allow_blank=True,
        default="",
        help_text="Client-supplied idempotency key for exactly-once fallback processing",
    )
