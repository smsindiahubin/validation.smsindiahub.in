from rest_framework import serializers

from apps.templates.models import DltTemplate, TemplateStatus
from apps.templates.services import calculate_sms_segments


class DltTemplateSerializer(serializers.ModelSerializer):
    segment_info = serializers.SerializerMethodField()
    masked_key = serializers.CharField(source="masked_api_key", read_only=True)
    has_api_key = serializers.BooleanField(read_only=True)
    tenant_id = serializers.UUIDField(source="tenant.id", read_only=True)
    company_name = serializers.SerializerMethodField()
    api_key = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        help_text="Provider API Key for this service template.",
    )

    class Meta:
        model = DltTemplate
        fields = [
            "id",
            "tenant_id",
            "company_name",
            "template_name",
            "pe_id",
            "category",
            "dlt_template_id",
            "sender_header",
            "channel",
            "template_body",
            "api_key",
            "masked_key",
            "has_api_key",
            "status",
            "is_active",
            "segment_info",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant_id", "company_name", "masked_key", "has_api_key", "status", "created_at", "updated_at"]

    def get_company_name(self, obj) -> str:
        if obj.tenant:
            return obj.tenant.company_name or obj.tenant.name
        return ""

    def get_segment_info(self, obj) -> dict:
        return calculate_sms_segments(obj.template_body)

    def validate(self, attrs):
        channel = attrs.get("channel", getattr(self.instance, "channel", "SMS"))
        sender_header = attrs.get("sender_header", getattr(self.instance, "sender_header", "")).strip().upper()
        dlt_template_id = str(attrs.get("dlt_template_id", getattr(self.instance, "dlt_template_id", ""))).strip()
        pe_id = str(attrs.get("pe_id", getattr(self.instance, "pe_id", ""))).strip()

        attrs["sender_header"] = sender_header
        attrs["dlt_template_id"] = dlt_template_id
        attrs["pe_id"] = pe_id

        if channel == "SMS":
            if len(sender_header) != 6 or not sender_header.isalpha():
                raise serializers.ValidationError({
                    "sender_header": "DLT SMS sender header must be exactly 6 uppercase alphabetic characters (e.g. 'IIDMTB')."
                })
            if not dlt_template_id.isdigit() or not (10 <= len(dlt_template_id) <= 24):
                raise serializers.ValidationError({
                    "dlt_template_id": "DLT template ID must be 10 to 24 numeric digits."
                })
            if pe_id and (not pe_id.isdigit() or not (10 <= len(pe_id) <= 24)):
                raise serializers.ValidationError({
                    "pe_id": "Principal Entity ID (PE ID) must be 10 to 24 numeric digits."
                })
        else:
            if not sender_header:
                attrs["sender_header"] = "SMSHUB"
            if not dlt_template_id:
                raise serializers.ValidationError({
                    "dlt_template_id": "Template ID is required."
                })

        return attrs


class TemplatePreviewSerializer(serializers.Serializer):
    template_id = serializers.UUIDField(required=False)
    template_body = serializers.CharField(required=False)
    variables = serializers.ListField(child=serializers.CharField(), required=False, default=list)
