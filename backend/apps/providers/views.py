import html
import json
import logging
import random
import re
import urllib.error
import urllib.request
import uuid
from django.db import transaction
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.accounts.models import User
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.pricing.models import ChannelType
from apps.providers.models import TenantEmailConfig, TenantVoiceConfig, TenantWhatsAppConfig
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


class TenantEmailConfigView(APIView):
    """
    Tenant SendGrid Configuration API.
    Enables authenticated customer tenants to view and update their dedicated SendGrid email credentials.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        tenant = _resolve_provider_tenant(request)
        config, _ = TenantEmailConfig.objects.get_or_create(
            tenant=tenant,
            defaults={
                "provider_name": "SENDGRID",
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
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )

    def post(self, request):
        tenant = _resolve_provider_tenant(request)
        config, _ = TenantEmailConfig.objects.get_or_create(tenant=tenant)
        payload = request.data.copy() if hasattr(request.data, "copy") else dict(request.data)
        api_key_val = payload.pop("api_key", None)

        serializer = TenantEmailConfigSerializer(config, data=payload, partial=True)
        serializer.is_valid(raise_exception=True)

        # Update api_key only if supplied non-empty
        if api_key_val and str(api_key_val).strip():
            clean_key = str(api_key_val).strip()
            if not (clean_key.startswith("SG.") or clean_key.startswith("SG_MOCK")):
                raise ValidationError({"api_key": "SendGrid API keys must begin with 'SG.'"})
            serializer.save(api_key=clean_key)
        else:
            serializer.save()

        from apps.audit.models import AuditAction
        from apps.audit.services import AuditService

        AuditService.log_request_action(
            request,
            tenant=tenant,
            action=AuditAction.TEMPLATE_UPDATED,
            resource_type="PROVIDER_CONFIG",
            resource_id=str(config.id),
            details={
                "summary": f"Updated SendGrid Email configuration (from: {config.from_email})",
                "channel": "EMAIL",
                "from_email": config.from_email,
            },
        )

        return Response(
            {
                "status": "success",
                "data": TenantEmailConfigSerializer(config).data,
                "message": "SendGrid Email configuration saved successfully.",
                "error": None,
            },
            status=status.HTTP_200_OK,
        )


class SendGridEmailDispatchView(APIView):
    """
    Live SendGrid Dynamic Email Dispatch API.
    Accepts comma-separated recipients, SendGrid template ID, from email, and body format
    directly from the UI fields, dispatches to SendGrid Web API v3, and stores configuration.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"

    def post(self, request):
        tenant = _resolve_provider_tenant(request)

        # Get or update stored email config
        email_config, _ = TenantEmailConfig.objects.get_or_create(tenant=tenant)

        raw_recipients = request.data.get("recipients", "")
        template_name = request.data.get("template_name", "SMSINDIAHUB emails").strip()
        template_id = request.data.get("template_id", "d-231f609c79ea48669aff7d4f278d301c").strip()
        from_email = request.data.get("from_email", "abhishek71smsindiahub@gmail.com").strip()
        from_name = request.data.get("from_name", "SMSIndiaHub Auth").strip()
        subject = request.data.get("subject", "Your Verification Code — SMSIndiaHub").strip()
        email_body = request.data.get("email_body", "Your verification code for SMSIndiaHub is ##var##. Valid for 5 minutes. Do not share this OTP with anyone.")
        otp_code = str(request.data.get("otp_code") or random.randint(100000, 999999))
        api_key = (request.data.get("api_key") or email_config.api_key or "").strip()

        # Update saved email config in DB
        email_config.template_name = template_name
        email_config.template_id = template_id
        email_config.from_email = from_email
        email_config.from_name = from_name
        if api_key and (api_key.startswith("SG.") or api_key.startswith("SG_MOCK")):
            email_config.api_key = api_key
        email_config.save()

        # Parse recipients (comma-separated or list)
        recipient_list = []
        if isinstance(raw_recipients, list):
            recipient_list = [r.strip().lower() for r in raw_recipients if r and str(r).strip()]
        elif isinstance(raw_recipients, str):
            for part in raw_recipients.split(","):
                clean = part.strip().lower()
                if clean:
                    recipient_list.append(clean)

        if not recipient_list:
            raise ValidationError({"recipients": "At least one recipient email address is required (e.g. user1@example.com, user2@example.com)."})

        # Validate syntax
        invalid_emails = [r for r in recipient_list if not re.match(self.EMAIL_REGEX, r)]
        if invalid_emails:
            raise ValidationError({"recipients": f"Invalid email format: {', '.join(invalid_emails)}"})

        # Render message text by replacing ##var## with otp_code
        rendered_body = email_body.replace("##var##", otp_code).replace("{#var#}", otp_code).replace("{otp}", otp_code)

        results = []
        successful_count = 0
        failed_count = 0

        # Check if live SendGrid API key is provided
        is_live_sg_key = api_key and api_key.startswith("SG.") and not "mock" in api_key.lower()

        for recipient in recipient_list:
            correlation_id = f"SG-{uuid.uuid4().hex[:12].upper()}"

            if is_live_sg_key:
                # Live SendGrid v3 API call
                try:
                    personalization = {
                        "to": [{"email": recipient}],
                        "dynamic_template_data": {
                            "otp": otp_code,
                            "code": otp_code,
                            "template_name": template_name,
                            "body": rendered_body,
                        },
                    }
                    clean_subject = re.sub(r"[\r\n]+", " ", subject).strip() or "Your Verification Code — SMSIndiaHub"
                    safe_html_body = html.escape(rendered_body).replace("\n", "<br/>")
                    payload = {
                        "personalizations": [personalization],
                        "from": {"email": from_email, "name": from_name},
                        "subject": clean_subject,
                        "content": [{"type": "text/html", "value": f"<p>{safe_html_body}</p>"}],
                        "custom_args": {"correlation_id": correlation_id},
                    }
                    if template_id and template_id.startswith("d-"):
                        payload["template_id"] = template_id

                    req_data = json.dumps(payload).encode("utf-8")
                    req = urllib.request.Request(
                        self.SENDGRID_API_URL,
                        data=req_data,
                        headers={
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                            "User-Agent": "SMSIndiaHub-OTP-Validator/2.5",
                        },
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=10) as resp:
                        status_code = resp.status
                        x_msg_id = resp.headers.get("X-Message-Id", correlation_id)
                        successful_count += 1
                        results.append({
                            "recipient": recipient,
                            "status": "ACCEPTED",
                            "message_id": x_msg_id,
                            "gateway": "SENDGRID_LIVE_V3",
                            "status_code": status_code,
                            "otp": otp_code,
                        })
                except urllib.error.HTTPError as http_err:
                    error_body = ""
                    try:
                        error_body = http_err.read().decode("utf-8")
                    except Exception:
                        pass
                    failed_count += 1
                    results.append({
                        "recipient": recipient,
                        "status": "FAILED",
                        "error": f"SendGrid error ({http_err.code}): {http_err.reason}",
                        "details": error_body,
                        "gateway": "SENDGRID_LIVE_V3",
                    })
                except Exception as exc:
                    failed_count += 1
                    results.append({
                        "recipient": recipient,
                        "status": "FAILED",
                        "error": str(exc),
                        "gateway": "SENDGRID_LIVE_V3",
                    })
            else:
                # Simulated / Sandbox SendGrid Dispatch
                successful_count += 1
                results.append({
                    "recipient": recipient,
                    "status": "ACCEPTED",
                    "message_id": correlation_id,
                    "gateway": "SENDGRID_SANDBOX",
                    "status_code": 202,
                    "otp": otp_code,
                    "rendered_text": rendered_body,
                })

        overall_status = "success" if successful_count > 0 else "error"

        return Response(
            {
                "status": overall_status,
                "message": f"Dispatched email to {successful_count} recipient(s)." if successful_count > 0 else "Failed to dispatch emails.",
                "data": {
                    "template_name": template_name,
                    "template_id": template_id,
                    "from_email": from_email,
                    "from_name": from_name,
                    "subject": subject,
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
