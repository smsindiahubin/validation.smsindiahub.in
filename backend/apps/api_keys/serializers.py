from rest_framework import serializers

from apps.api_keys.models import ApiKey, ApiKeyEnvironment, ApiKeyHistory, ApiKeyScope, TenantIpRule


class ApiKeySerializer(serializers.ModelSerializer):
    """
    Serializer for public inspection of an API key.
    INVARIANT: The hashed_key is NEVER exposed in the output.
    """

    renewal_date = serializers.SerializerMethodField()
    raw_key = serializers.SerializerMethodField()
    secret_key = serializers.SerializerMethodField()

    class Meta:
        model = ApiKey
        fields = [
            "id",
            "name",
            "prefix",
            "raw_key",
            "secret_key",
            "environment",
            "scopes",
            "is_active",
            "expires_at",
            "renewal_date",
            "last_used_at",
            "revoked_at",
            "created_at",
        ]
        read_only_fields = fields

    def get_renewal_date(self, obj):
        return obj.expires_at.date().isoformat() if obj.expires_at else None

    def get_raw_key(self, obj):
        return obj.get_plaintext_key()

    def get_secret_key(self, obj):
        return obj.get_plaintext_key()


class ApiKeyHistorySerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="tenant.company_name", read_only=True)
    renewal_date_str = serializers.SerializerMethodField()

    class Meta:
        model = ApiKeyHistory
        fields = [
            "id",
            "tenant",
            "company_name",
            "api_key",
            "user_name",
            "user_email",
            "action",
            "key_name",
            "key_prefix",
            "masked_key",
            "renewal_date",
            "renewal_date_str",
            "notes",
            "created_at",
        ]
        read_only_fields = fields

    def get_renewal_date_str(self, obj):
        return obj.renewal_date.date().isoformat() if obj.renewal_date else None


class ApiKeyCreateSerializer(serializers.Serializer):
    """
    Serializer for provisioning a new API key.
    """

    name = serializers.CharField(max_length=100, default="Primary API Key")
    environment = serializers.ChoiceField(choices=ApiKeyEnvironment.choices, default=ApiKeyEnvironment.LIVE)
    scopes = serializers.ListField(
        child=serializers.ChoiceField(choices=ApiKeyScope.choices),
        default=[ApiKeyScope.OTP_SEND, ApiKeyScope.OTP_VERIFY, ApiKeyScope.REPORTS_READ],
    )
    expires_at = serializers.DateTimeField(required=False, allow_null=True)


class TenantIpRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantIpRule
        fields = [
            "id",
            "ip_address",
            "description",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]
