from rest_framework import serializers
from apps.telephony.models import (
    InboundCallEvent,
    MissedCallNumber,
    MissedCallVerificationRequest,
    VerificationStatus,
)


class MissedCallNumberSerializer(serializers.ModelSerializer):
    """
    Serializer for Missed Call numbers.
    Used in both Admin inventory management and Customer assigned number views.
    """

    tenant_name = serializers.CharField(source="assigned_tenant.name", read_only=True)
    tenant_id = serializers.UUIDField(source="assigned_tenant.id", read_only=True)
    status_label = serializers.CharField(source="display_status", read_only=True)
    assigned_user_name = serializers.SerializerMethodField()
    assigned_user_email = serializers.SerializerMethodField()
    assigned_company_name = serializers.SerializerMethodField()
    assigned_date = serializers.SerializerMethodField()

    class Meta:
        model = MissedCallNumber
        fields = [
            "id",
            "phone_number",
            "provider_name",
            "is_active",
            "status_label",
            "assigned_tenant",
            "tenant_id",
            "tenant_name",
            "assigned_user_name",
            "assigned_user_email",
            "assigned_company_name",
            "assigned_date",
            "assigned_at",
            "assignment_notes",
            "created_at",
        ]
        read_only_fields = ["id", "assigned_at", "created_at"]

    def get_assigned_user_name(self, obj):
        if not obj.assigned_tenant:
            return None
        primary_user = obj.assigned_tenant.users.filter(role="CUSTOMER").first() or obj.assigned_tenant.users.first()
        if primary_user:
            full_name = f"{primary_user.first_name} {primary_user.last_name}".strip()
            return full_name if full_name else (obj.assigned_tenant.company_name or obj.assigned_tenant.name)
        return obj.assigned_tenant.company_name or obj.assigned_tenant.name

    def get_assigned_user_email(self, obj):
        if not obj.assigned_tenant:
            return None
        primary_user = obj.assigned_tenant.users.filter(role="CUSTOMER").first() or obj.assigned_tenant.users.first()
        if primary_user:
            return primary_user.email
        return obj.assigned_tenant.contact_email

    def get_assigned_company_name(self, obj):
        if not obj.assigned_tenant:
            return None
        return obj.assigned_tenant.company_name or obj.assigned_tenant.name

    def get_assigned_date(self, obj):
        if obj.assigned_at:
            return obj.assigned_at.strftime("%Y-%m-%d %H:%M")
        return None


class MissedCallVerificationRequestCreateSerializer(serializers.Serializer):
    """
    Serializer for initiating a new Missed Call verification request.
    """

    recipient_phone = serializers.CharField(
        required=True,
        max_length=32,
        help_text="End-user mobile number to be verified.",
    )
    customer_reference_id = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=128,
        help_text="Optional client-supplied reference tracking ID.",
    )
    validity_seconds = serializers.IntegerField(
        required=False,
        default=300,
        min_value=30,
        max_value=900,
        help_text="Validity period in seconds (default 300s = 5 mins).",
    )
    idempotency_key = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=128,
    )

    def validate_recipient_phone(self, value: str) -> str:
        clean = value.strip().replace(" ", "").replace("-", "")
        if not clean.replace("+", "").isdigit() or len(clean.replace("+", "")) < 8:
            raise serializers.ValidationError("Please provide a valid mobile number.")
        return clean


class MissedCallVerificationRequestDetailSerializer(serializers.ModelSerializer):
    """
    Detailed serializer for customer verification records and status checks.
    Uses simple, business-friendly labels instead of internal technical codes.
    """

    called_number = serializers.CharField(source="assigned_number.phone_number", read_only=True)
    simple_status = serializers.CharField(source="simple_status_label", read_only=True)

    class Meta:
        model = MissedCallVerificationRequest
        fields = [
            "id",
            "recipient_phone",
            "called_number",
            "customer_reference_id",
            "status",
            "simple_status",
            "validity_seconds",
            "expires_at",
            "verified_at",
            "caller_number",
            "call_duration",
            "provider_call_id",
            "failure_reason",
            "created_at",
        ]
        read_only_fields = fields


class InboundCallWebhookSerializer(serializers.Serializer):
    """
    Serializer for incoming provider call webhooks.
    Accepts called_number, caller_number, call_id, status, duration.
    """

    called_number = serializers.CharField(required=True)
    caller_number = serializers.CharField(required=True)
    provider_call_id = serializers.CharField(required=True)
    call_status = serializers.CharField(required=False, default="MISSED")
    call_duration = serializers.IntegerField(required=False, default=0)
    provider_name = serializers.CharField(required=False, default="SMSINDIAHUB")

    def validate_called_number(self, value: str) -> str:
        return value.strip().replace(" ", "").replace("-", "")

    def validate_caller_number(self, value: str) -> str:
        return value.strip().replace(" ", "").replace("-", "")
