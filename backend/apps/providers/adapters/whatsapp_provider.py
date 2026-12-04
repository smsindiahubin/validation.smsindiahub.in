import json
import logging
import re
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional

from apps.providers.adapters.base import (
    BaseProviderAdapter,
    ProviderOutcome,
    ProviderSubmissionResult,
)

logger = logging.getLogger(__name__)


class WhatsAppProviderAdapter(BaseProviderAdapter):
    """
    WhatsApp Business Cloud API / Omni (omni.smsindiahub.in) adapter.
    Uses the customer tenant's configured Omni API key, Phone Number ID,
    template name, language, and button settings to dispatch live OTPs,
    falling back to sandbox simulation when no per-tenant Omni config is set.
    """

    DEFAULT_BASE_URL = "https://omni.smsindiahub.in/v23.0"
    E164_REGEX = r"^\+[1-9]\d{7,14}$"

    def __init__(self, simulate_fail: bool = False, tenant: Optional[Any] = None):
        self.simulate_fail = simulate_fail
        self.tenant = tenant

    def _get_tenant_config(self):
        if not self.tenant:
            return None
        try:
            from apps.providers.models import TenantWhatsAppConfig

            return TenantWhatsAppConfig.objects.filter(tenant=self.tenant, is_active=True).first()
        except Exception:
            return getattr(self.tenant, "whatsapp_config", None)

    @staticmethod
    def _extract_otp_code(message_text: str, metadata: Optional[Dict[str, Any]]) -> str:
        if metadata and metadata.get("otp_code"):
            return str(metadata["otp_code"]).strip()
        match = re.search(r"\b([A-Za-z0-9]{4,10})\b", message_text or "")
        # Prefer numeric code if present
        num_match = re.search(r"\b(\d{4,10})\b", message_text or "")
        if num_match:
            return num_match.group(1)
        return match.group(1) if match else (message_text or "").strip()

    def submit_message(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        cleaned_phone = recipient.strip().replace(" ", "").replace("-", "")

        # 1. Validate E.164 phone syntax
        if not re.match(self.E164_REGEX, cleaned_phone):
            logger.warning("Invalid phone recipient for WhatsApp: %s", cleaned_phone)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="INVALID_E164_PHONE",
                error_message="Recipient phone number must follow valid E.164 format.",
                raw_response_redacted={"recipient_rejected": True},
            )

        if self.simulate_fail or cleaned_phone.endswith("00000"):
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="WA_NOT_REGISTERED",
                error_message="User is not registered on WhatsApp.",
                raw_response_redacted={"wa_status": "UNREGISTERED_USER"},
            )

        # 2. Check for customer's live Omni (omni.smsindiahub.in) configuration
        cfg = self._get_tenant_config()
        if cfg and cfg.is_configured:
            return self._dispatch_omni_live(cfg, cleaned_phone, message_text, correlation_id, metadata)

        # 3. Simulated WhatsApp Cloud API Gateway response (sandbox / unconfigured tenant)
        provider_ref = f"wamid.{uuid.uuid4().hex}"
        return ProviderSubmissionResult(
            outcome=ProviderOutcome.ACCEPTED,
            provider_reference_id=provider_ref,
            raw_response_redacted={
                "messaging_product": "whatsapp",
                "gateway": "WHATSAPP_SANDBOX",
                "contacts": [{"wa_id": cleaned_phone.replace("+", "")}],
                "messages": [{"id": provider_ref}],
            },
        )

    def _dispatch_omni_live(
        self,
        cfg: Any,
        cleaned_phone: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]],
    ) -> ProviderSubmissionResult:
        from django.conf import settings

        otp_code = self._extract_otp_code(message_text, metadata)
        configured_base = (cfg.api_base_url or "").strip().rstrip("/")
        if configured_base == "https://rcspro.in/v23.0":
            configured_base = ""
        base_url = (
            configured_base
            or getattr(settings, "WHATSAPP_API_BASE_URL", "")
            or self.DEFAULT_BASE_URL
        ).rstrip("/")
        from common.webhook_security import validate_safe_external_https_url

        allowed_hosts = getattr(
            settings,
            "WHATSAPP_ALLOWED_HOSTS",
            {"omni.smsindiahub.in", "graph.facebook.com"},
        )
        safe_base_url = validate_safe_external_https_url(base_url, allowed_hosts=allowed_hosts)
        endpoint = f"{safe_base_url}/{cfg.phone_number_id}/messages"

        components = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": otp_code}],
            }
        ]
        if getattr(cfg, "button_type", "COPY_CODE") == "COPY_CODE":
            components.append(
                {
                    "type": "button",
                    "sub_type": "url",
                    "index": "0",
                    "parameters": [{"type": "text", "text": otp_code}],
                }
            )

        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": cleaned_phone.lstrip("+"),
            "type": "template",
            "template": {
                "name": cfg.template_name,
                "language": {"code": cfg.template_lang or "en"},
                "components": components,
            },
            "biz_opaque_callback_data": str(correlation_id),
        }

        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {cfg.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw_body = resp.read().decode("utf-8", errors="replace")
                resp_json = json.loads(raw_body) if raw_body else {}
                messages = resp_json.get("messages") or []
                provider_ref = (
                    messages[0].get("id")
                    if messages and isinstance(messages[0], dict) and messages[0].get("id")
                    else f"wamid.{uuid.uuid4().hex}"
                )
                return ProviderSubmissionResult(
                    outcome=ProviderOutcome.ACCEPTED,
                    provider_reference_id=provider_ref,
                    raw_response_redacted={
                        "messaging_product": "whatsapp",
                        "gateway": "OMNI_RCSPRO_LIVE",
                        "phone_number_id": cfg.phone_number_id,
                        "template_name": cfg.template_name,
                        "messages": [{"id": provider_ref}],
                    },
                )
        except urllib.error.HTTPError as http_err:
            err_body = ""
            try:
                err_body = http_err.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            err_msg = f"WhatsApp gateway HTTP {http_err.code}"
            err_code = f"WA_HTTP_{http_err.code}"
            try:
                parsed_err = json.loads(err_body)
                meta_err = parsed_err.get("error") or {}
                if isinstance(meta_err, dict) and (meta_err.get("error_user_msg") or meta_err.get("message")):
                    err_msg = str(meta_err.get("error_user_msg") or meta_err.get("message"))[:250]
                if isinstance(meta_err, dict) and meta_err.get("code"):
                    err_code = f"WA_{meta_err['code']}"
            except Exception:
                if err_body:
                    err_msg = err_body[:250]

            outcome = ProviderOutcome.UNKNOWN if http_err.code >= 500 else ProviderOutcome.REJECTED
            logger.warning("Omni WhatsApp dispatch failed (%s): %s", http_err.code, err_msg)
            return ProviderSubmissionResult(
                outcome=outcome,
                error_code=err_code,
                error_message=err_msg,
                raw_response_redacted={
                    "gateway": "OMNI_RCSPRO_LIVE",
                    "http_status": http_err.code,
                    "error_code": err_code,
                },
            )
        except Exception as exc:
            logger.warning("Omni WhatsApp dispatch network/timeout error: %s", str(exc))
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code="WA_GATEWAY_UNREACHABLE",
                error_message=f"WhatsApp gateway connection failed: {str(exc)[:200]}",
                raw_response_redacted={"gateway": "OMNI_RCSPRO_LIVE", "network_error": True},
            )
