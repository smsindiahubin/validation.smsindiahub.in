import logging
import random
import re
import uuid
from django.db import transaction
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.pricing.models import ChannelType
from apps.providers.adapters.base import ProviderOutcome
from apps.providers.adapters.email_provider import EmailProviderAdapter
from apps.providers.models import EmailProviderType, TenantEmailConfig, TenantVoiceConfig, TenantWhatsAppConfig
from apps.providers.serializers import (
    TenantEmailConfigSerializer,
    TenantVoiceConfigSerializer,
    TenantWhatsAppConfigSerializer,
)
from apps.templates.models import DltTemplate
from apps.tenants.models import Tenant

logger = logging.getLogger(__name__)


def _resolve_provider_tenant(request) -> Tenant:
    user = getattr(request, "user", None)
    api_key = getattr(request, "api_key", None)

    if getattr(request, "tenant", None):
        return request.tenant
    if api_key and getattr(api_key, "tenant", None):
        return api_key.tenant
    if user and user.is_authenticated and getattr(user, "tenant", None):
        return user.tenant

    raise PermissionDenied("Authentication with an active tenant account is required.")


def _save_email_provider_config(config: TenantEmailConfig, validated_data: dict, raw_secret: str = "") -> TenantEmailConfig:
    """
    Persists active multi-provider Email settings and updates config.provider_profiles
    so each provider keeps its own encrypted secret and template metadata independently.
    """
    prov = (validated_data.get("provider_name") or config.provider_name or EmailProviderType.SENDGRID).strip().upper()
    config.provider_name = prov
    for field in (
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
        "is_active",
    ):
        if field in validated_data and validated_data[field] is not None:
            setattr(config, field, validated_data[field])

    profiles = dict(config.provider_profiles or {})
    entry = dict(profiles.get(prov) or {})
    entry.update(
        {
            "from_email": config.from_email or "",
            "from_name": config.from_name or "SMSIndiaHub Auth",
            "template_name": config.template_name or "",
            "template_id": config.template_id or "",
            "subject": config.subject or "",
            "contact_number": config.contact_number or "",
            "reply_to_email": config.reply_to_email or "",
            "provider_region": config.provider_region or "in",
            "smtp_host": config.smtp_host or ("smtp.gmail.com" if prov == EmailProviderType.GMAIL else ""),
            "smtp_port": config.smtp_port or 587,
            "smtp_username": config.smtp_username or "",
            "smtp_use_tls": bool(config.smtp_use_tls),
        }
    )
    profiles[prov] = entry
    config.provider_profiles = profiles

    clean_secret = (raw_secret or "").strip()
    if clean_secret:
        config.set_provider_secret(prov, clean_secret)
    else:
        existing_secret = config.get_provider_secret(prov)
        config.api_key = existing_secret if prov == EmailProviderType.SENDGRID else ""

    config.save()
    return config


class TenantEmailConfigView(APIView):
    """
    Multi-Provider Tenant Email OTP Configuration API.
    Supports SendGrid, Zoho ZeptoMail, Brevo, Resend, Mailchimp (Mandrill), Gmail, and Custom SMTP.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        tenant = _resolve_provider_tenant(request)
        config, _ = TenantEmailConfig.objects.get_or_create(
            tenant=tenant,
            defaults={
                "provider_name": EmailProviderType.SENDGRID,
                "api_key": "",
                "from_email": tenant.contact_email or "noreply@validation.smsindiahub.in",
                "from_name": tenant.company_name or tenant.name or "SMSIndiaHub Auth",
                "template_name": "",
                "template_id": "",
                "contact_number": tenant.contact_phone or "",
                "is_active": True,
            },
        )
        serializer = TenantEmailConfigSerializer(config)
        return Response({"status": "success", "data": serializer.data, "error": None})

    def post(self, request):
        tenant = _resolve_provider_tenant(request)
        config, _ = TenantEmailConfig.objects.get_or_create(
            tenant=tenant,
            defaults={
                "provider_name": EmailProviderType.SENDGRID,
                "api_key": "",
                "from_email": tenant.contact_email or "noreply@validation.smsindiahub.in",
                "from_name": tenant.company_name or tenant.name or "SMSIndiaHub Auth",
            },
        )
        payload = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        serializer = TenantEmailConfigSerializer(config, data=payload, partial=True)
        serializer.is_valid(raise_exception=True)
        validated = dict(serializer.validated_data)
        raw_secret = validated.pop("api_key", "")
        _save_email_provider_config(config, validated, raw_secret=raw_secret)

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TEMPLATE_UPDATED,
            resource_type="PROVIDER_CONFIG",
            resource_id=str(config.id),
            details={
                "summary": f"Updated {config.provider_name} Email configuration (from: {config.from_email})",
                "channel": "EMAIL",
                "provider_name": config.provider_name,
                "from_email": config.from_email,
            },
        )

        return Response(
            {
                "status": "success",
                "data": TenantEmailConfigSerializer(config).data,
                "message": f"{config.get_provider_name_display()} Email configuration saved successfully.",
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class SendGridEmailDispatchView(APIView):
    """
    Live Multi-Provider Email Dispatch API (reusing EmailProviderAdapter).
    Saves the selected provider settings and dispatches OTP test emails via the active provider.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    def post(self, request):
        tenant = _resolve_provider_tenant(request)
        email_config, _ = TenantEmailConfig.objects.get_or_create(
            tenant=tenant,
            defaults={
                "provider_name": EmailProviderType.SENDGRID,
                "from_email": tenant.contact_email or "noreply@validation.smsindiahub.in",
                "from_name": tenant.company_name or tenant.name or "SMSIndiaHub Auth",
            },
        )

        raw_data = request.data.copy() if hasattr(request.data, "copy") else dict(request.data or {})
        raw_recipients = raw_data.pop("recipients", "")
        email_body = str(
            raw_data.pop(
                "email_body",
                "Your verification code for SMSIndiaHub is ##var##. Valid for 5 minutes. Do not share this OTP with anyone.",
            )
        )
        otp_code = str(raw_data.pop("otp_code", "") or random.randint(100000, 999999))
        raw_data.pop("tenant_id", None)

        serializer = TenantEmailConfigSerializer(email_config, data=raw_data, partial=True)
        serializer.is_valid(raise_exception=True)
        validated = dict(serializer.validated_data)
        raw_secret = validated.pop("api_key", "")
        _save_email_provider_config(email_config, validated, raw_secret=raw_secret)

        recipient_list = []
        if isinstance(raw_recipients, list):
            recipient_list = [str(r).strip().lower() for r in raw_recipients if r and str(r).strip()]
        elif isinstance(raw_recipients, str):
            recipient_list = [part.strip().lower() for part in raw_recipients.split(",") if part.strip()]

        if not recipient_list:
            raise ValidationError(
                {"recipients": "At least one recipient email address is required (e.g. user1@example.com, user2@example.com)."}
            )

        invalid_emails = [r for r in recipient_list if not re.match(self.EMAIL_REGEX, r)]
        if invalid_emails:
            raise ValidationError({"recipients": f"Invalid email format: {', '.join(invalid_emails)}"})

        rendered_body = (
            email_body.replace("##var##", otp_code)
            .replace("{#var#}", otp_code)
            .replace("{otp}", otp_code)
            .replace("{{OTP}}", otp_code)
        )
        adapter = EmailProviderAdapter(tenant=tenant)

        results = []
        successful_count = 0
        failed_count = 0
        for recipient in recipient_list:
            correlation_id = f"MAIL-{uuid.uuid4().hex[:12].upper()}"
            res = adapter.submit_message(
                recipient=recipient,
                message_text=rendered_body,
                correlation_id=correlation_id,
                metadata={"otp_code": otp_code, "subject": email_config.subject or ""},
            )
            gateway_used = (res.raw_response_redacted or {}).get("gateway", email_config.provider_name)
            if res.outcome == ProviderOutcome.ACCEPTED:
                successful_count += 1
                results.append(
                    {
                        "recipient": recipient,
                        "status": "ACCEPTED",
                        "message_id": res.provider_reference_id or correlation_id,
                        "gateway": gateway_used,
                        "status_code": (res.raw_response_redacted or {}).get("status_code", 200),
                        "otp": otp_code,
                        "rendered_text": rendered_body,
                    }
                )
            else:
                failed_count += 1
                results.append(
                    {
                        "recipient": recipient,
                        "status": "FAILED",
                        "error": res.error_message or res.error_code or "Email dispatch failed.",
                        "details": (res.raw_response_redacted or {}).get("detail", ""),
                        "gateway": gateway_used,
                    }
                )

        overall_status = "success" if successful_count > 0 else "error"
        return Response(
            {
                "status": overall_status,
                "message": (
                    f"Dispatched email via {email_config.get_provider_name_display()} to {successful_count} recipient(s)."
                    if successful_count > 0
                    else f"Failed to dispatch emails via {email_config.get_provider_name_display()}."
                ),
                "data": {
                    "provider_name": email_config.provider_name,
                    "template_name": email_config.template_name,
                    "template_id": email_config.template_id,
                    "from_email": email_config.from_email,
                    "from_name": email_config.from_name,
                    "subject": adapter._resolved_subject(),
                    "otp_code": otp_code,
                    "rendered_body": rendered_body,
                    "total_recipients": len(recipient_list),
                    "successful_dispatches": successful_count,
                    "failed_dispatches": failed_count,
                    "results": results,
                },
                "error": None if overall_status == "success" else "All email dispatches failed.",
            },
            status=status.HTTP_200_OK if overall_status == "success" else status.HTTP_400_BAD_REQUEST,
        )


def _sync_channel_dlt_template(
    *,
    tenant: Tenant,
    channel: str,
    display_name: str,
    sender_header: str,
    pe_id: str,
    category: str,
    template_id: str,
    template_body: str,
    is_active: bool,
    api_key: str = "",
):
    """Upserts a matching DltTemplate record so channel configs and template listings stay in sync."""
    tmpl = (
        DltTemplate.objects.filter(tenant=tenant, dlt_template_id=template_id).first()
        or DltTemplate.objects.filter(tenant=tenant, channel=channel).first()
    )
    if tmpl:
        tmpl.template_name = display_name
        tmpl.sender_header = (sender_header or "SMSHUB")[:32]
        tmpl.pe_id = (pe_id or "")[:32]
        tmpl.category = category or "OTP"
        tmpl.dlt_template_id = template_id
        tmpl.template_body = template_body
        tmpl.is_active = is_active
        if api_key:
            tmpl.api_key = api_key
        tmpl.save()
    else:
        DltTemplate.objects.create(
            tenant=tenant,
            template_name=display_name,
            sender_header=(sender_header or "SMSHUB")[:32],
            pe_id=(pe_id or "")[:32],
            category=category or "OTP",
            dlt_template_id=template_id,
            template_body=template_body,
            api_key=api_key,
            channel=channel,
            is_active=is_active,
        )


class TenantWhatsAppConfigView(APIView):
    """
    Per-Tenant WhatsApp (Omni / omni.smsindiahub.in) Configuration API.
    Supports both Universal API Key (`X-API-Key` / `Authorization: Bearer ...`)
    and authenticated customer browser sessions.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def _get_tenant(self, request) -> Tenant:
        tenant = getattr(request, "tenant", None) or getattr(request.user, "tenant", None)
        if not tenant:
            raise PermissionDenied("Authenticated customer tenant account is required.")
        return tenant

    def get(self, request):
        tenant = self._get_tenant(request)
        config = TenantWhatsAppConfig.objects.filter(tenant=tenant).first()
        if not config:
            # Return non-persistent defaults so UI shows unconfigured state cleanly
            return Response(
                {
                    "status": "success",
                    "data": {
                        "id": None,
                        "provider_name": "OMNI_RCSPRO",
                        "masked_key": "",
                        "is_configured": False,
                        "phone_number_id": "",
                        "waba_id": "",
                        "template_name": "smsindiahub_otp",
                        "template_lang": "en",
                        "category": "AUTHENTICATION",
                        "button_type": "COPY_CODE",
                        "template_body": "Your verification code for SMSIndiaHub is {{OTP}}. Valid for 5 minutes. Do not share this OTP with anyone.",
                        "api_base_url": "https://omni.smsindiahub.in/v23.0",
                        "is_active": True,
                    },
                    "error": None,
                },
                status=status.HTTP_200_OK,
            )

        serializer = TenantWhatsAppConfigSerializer(config)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        tenant = self._get_tenant(request)
        config = TenantWhatsAppConfig.objects.filter(tenant=tenant).first()

        raw_api_key = str(request.data.get("api_key", "") or "").strip()
        if not raw_api_key and (not config or not config.api_key):
            raise ValidationError(
                {"api_key": "WhatsApp API Key (from Omni / omni.smsindiahub.in) is required to configure WhatsApp OTP."}
            )

        if not config:
            config = TenantWhatsAppConfig(tenant=tenant)

        serializer = TenantWhatsAppConfigSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            if raw_api_key:
                config.api_key = raw_api_key
            elif config.pk:
                serializer.validated_data.pop("api_key", None)
            # Enforce permanent platform WhatsApp base URL across all customers
            serializer.validated_data["api_base_url"] = "https://omni.smsindiahub.in/v23.0"
            config = serializer.save(tenant=tenant)

            _sync_channel_dlt_template(
                tenant=tenant,
                channel=ChannelType.WHATSAPP,
                display_name="WhatsApp OTP",
                sender_header=config.phone_number_id,
                pe_id=config.waba_id,
                category=config.category or "AUTHENTICATION",
                template_id=config.template_name,
                template_body=config.template_body,
                is_active=config.is_active,
                api_key=config.api_key,
            )

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TEMPLATE_UPDATED,
            resource_type="PROVIDER_CONFIG",
            resource_id=str(config.id),
            details={
                "summary": f"Updated WhatsApp Omni configuration ({config.template_name})",
                "channel": "WHATSAPP",
                "template_name": config.template_name,
            },
        )

        return Response(
            {
                "status": "success",
                "data": TenantWhatsAppConfigSerializer(config).data,
                "message": "WhatsApp Omni configuration and {{OTP}} template saved to database.",
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class TenantVoiceConfigView(APIView):
    """
    Per-Tenant Voice OTP (IVR / TTS) Configuration API.
    Supports both Universal API Key and authenticated customer browser sessions.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def _get_tenant(self, request) -> Tenant:
        tenant = getattr(request, "tenant", None) or getattr(request.user, "tenant", None)
        if not tenant:
            raise PermissionDenied("Authenticated customer tenant account is required.")
        return tenant

    def get(self, request):
        tenant = self._get_tenant(request)
        config = TenantVoiceConfig.objects.filter(tenant=tenant).first()
        if not config:
            return Response(
                {
                    "status": "success",
                    "data": {
                        "id": None,
                        "provider_name": "SMSINDIAHUB_VOICE",
                        "voice_user_id": "",
                        "masked_key": "",
                        "has_api_key": False,
                        "plan_id": "6",
                        "api_base_url": "https://voice.smsindiahub.in/vb-api/v2/broadcasting",
                        "caller_id": "+918047485001",
                        "template_name": "voice_otp_default",
                        "category": "OTP",
                        "voice_lang": "en-IN",
                        "voice_gender": "FEMALE",
                        "speech_rate": "SLOW",
                        "repeat_count": 2,
                        "template_body": "Hello. Your SMSIndiaHub verification code is {{OTP}}. Please do not share this code with anyone.",
                        "is_active": True,
                    },
                    "error": None,
                },
                status=status.HTTP_200_OK,
            )

        serializer = TenantVoiceConfigSerializer(config)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request):
        tenant = self._get_tenant(request)
        config = TenantVoiceConfig.objects.filter(tenant=tenant).first() or TenantVoiceConfig(tenant=tenant)

        raw_api_key = str(request.data.get("api_key", "") or "").strip()
        serializer = TenantVoiceConfigSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            if raw_api_key:
                config.api_key = raw_api_key
            elif config.pk:
                # Preserve existing api_key when omitted on partial update
                serializer.validated_data.pop("api_key", None)
            config = serializer.save(tenant=tenant)
            _sync_channel_dlt_template(
                tenant=tenant,
                channel=ChannelType.VOICE,
                display_name="Voice OTP",
                sender_header=config.caller_id,
                pe_id=config.voice_user_id or "",
                category=config.category or "OTP",
                template_id=config.template_name,
                template_body=config.template_body,
                is_active=config.is_active,
                api_key=config.api_key,
            )

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TEMPLATE_UPDATED,
            resource_type="PROVIDER_CONFIG",
            resource_id=str(config.id),
            details={
                "summary": f"Updated Voice OTP IVR configuration ({config.caller_id})",
                "channel": "VOICE",
                "caller_id": config.caller_id,
            },
        )

        return Response(
            {
                "status": "success",
                "data": TenantVoiceConfigSerializer(config).data,
                "message": "Voice OTP IVR/TTS template saved to database.",
                "error": None,
            },
            status=status.HTTP_200_OK,
        )
