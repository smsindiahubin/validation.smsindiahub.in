import json
import logging
import re
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional

from django.core.mail import send_mail

from apps.providers.adapters.base import (
    BaseProviderAdapter,
    ProviderOutcome,
    ProviderSubmissionResult,
)

logger = logging.getLogger(__name__)


class EmailProviderAdapter(BaseProviderAdapter):
    """
    Transactional Email provider adapter supporting SendGrid Web API v3 and SMTP fallback.
    Permits enterprise tenants to dispatch OTP emails through their dedicated SendGrid account
    with custom API Key, verified sender email, user name, and support number.
    """

    EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"

    def __init__(
        self,
        from_email: Optional[str] = None,
        from_name: str = "SMSIndiaHub Auth",
        api_key: Optional[str] = None,
        tenant: Optional[Any] = None,
        simulate_fail: bool = False,
    ):
        if from_email and str(from_email).strip():
            self.from_email = str(from_email).strip()
        else:
            from email.utils import parseaddr
            from django.conf import settings

            _, parsed_default = parseaddr(getattr(settings, "DEFAULT_FROM_EMAIL", "support@cwtipl.com"))
            self.from_email = parsed_default or "support@cwtipl.com"
        self.from_name = from_name
        self.api_key = api_key
        self.template_id = ""
        self.template_name = "SMSINDIAHUB emails"
        self.tenant = tenant
        self.simulate_fail = simulate_fail

        # Load tenant SendGrid configuration if available
        if self.tenant and hasattr(self.tenant, "email_config"):
            try:
                cfg = getattr(self.tenant, "email_config", None)
                if cfg and cfg.is_active:
                    if cfg.api_key:
                        self.api_key = cfg.api_key
                    if cfg.from_email:
                        self.from_email = cfg.from_email
                    if cfg.from_name:
                        self.from_name = cfg.from_name
                    if getattr(cfg, "template_id", ""):
                        self.template_id = str(cfg.template_id).strip()
                    if getattr(cfg, "template_name", ""):
                        self.template_name = str(cfg.template_name).strip()
            except Exception:
                pass
        if not self.api_key and self.tenant is None:
            from django.conf import settings

            email_backend = getattr(settings, "EMAIL_BACKEND", "")
            if "locmem" not in email_backend and "dummy" not in email_backend:
                env_sg = getattr(settings, "SENDGRID_API_KEY", "")
                if env_sg:
                    self.api_key = env_sg

    def submit_message(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        cleaned_email = recipient.strip().lower()

        # 1. Recipient syntax validation
        if not re.match(self.EMAIL_REGEX, cleaned_email):
            logger.warning("Invalid email recipient syntax: %s", cleaned_email)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="INVALID_EMAIL_RECIPIENT",
                error_message="The recipient email format is invalid.",
                raw_response_redacted={"recipient_rejected": True},
            )

        if self.simulate_fail:
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="SENDGRID_HANDSHAKE_FAILED",
                error_message="Upstream email gateway rejected connection.",
                raw_response_redacted={"status_code": 401},
            )

        # 2. Check if SendGrid API Key is configured
        if self.api_key and (self.api_key.startswith("SG.") or self.api_key.startswith("SG_MOCK")):
            return self._dispatch_sendgrid(cleaned_email, message_text, correlation_id, metadata=metadata)

        # 3. Fallback to standard Django mail relay / SMTP
        return self._dispatch_smtp_fallback(cleaned_email, message_text, correlation_id)

    @staticmethod
    def _extract_otp_code(message_text: str, metadata: Optional[Dict[str, Any]]) -> str:
        if metadata and metadata.get("otp_code"):
            return str(metadata["otp_code"]).strip()
        num_match = re.search(r"\b(\d{4,10})\b", message_text or "")
        return num_match.group(1) if num_match else ""

    def _dispatch_sendgrid(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        """
        Dispatches transactional OTP via SendGrid Web API v3.
        """
        from django.conf import settings

        subject = f"Your Verification Code — {self.from_name}"
        provider_ref = f"SG-{uuid.uuid4().hex[:16].upper()}"
        otp_code = self._extract_otp_code(message_text, metadata)
        sendgrid_url = getattr(settings, "SENDGRID_API_URL", "") or self.SENDGRID_API_URL

        # Test/Mock API key isolation
        if self.api_key and ("mock" in self.api_key.lower() or self.api_key.startswith("SG_MOCK")):
            logger.info("SendGrid Mock Dispatch: to=%s, from=%s", recipient, self.from_email)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.ACCEPTED,
                provider_reference_id=provider_ref,
                raw_response_redacted={
                    "gateway": "SENDGRID_MOCK_API_V3",
                    "subject": subject,
                    "from_email": self.from_email,
                    "from_name": self.from_name,
                    "template_id": self.template_id,
                    "provider_ref": provider_ref,
                    "status_code": 202,
                },
            )

        # Real SendGrid Web API v3 Request
        personalization: Dict[str, Any] = {
            "to": [{"email": recipient}],
        }
        if self.template_id and self.template_id.startswith("d-"):
            personalization["dynamic_template_data"] = {
                "otp": otp_code,
                "OTP": otp_code,
                "code": otp_code,
                "CODE": otp_code,
                "template_name": self.template_name,
                "body": message_text,
            }
        payload: Dict[str, Any] = {
            "personalizations": [personalization],
            "from": {"email": self.from_email, "name": self.from_name},
            "subject": subject,
            "content": [{"type": "text/plain", "value": message_text}],
            "custom_args": {"correlation_id": correlation_id},
        }
        if self.template_id and self.template_id.startswith("d-"):
            payload["template_id"] = self.template_id

        req_data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            sendgrid_url,
            data=req_data,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "User-Agent": "SMSIndiaHub-OTP-Validator/2.5",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=8) as response:
                status_code = response.status
                msg_id = response.headers.get("X-Message-Id", provider_ref)
                if status_code in (200, 201, 202):
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.ACCEPTED,
                        provider_reference_id=msg_id,
                        raw_response_redacted={
                            "gateway": "SENDGRID_WEB_API_V3",
                            "status_code": status_code,
                            "from_email": self.from_email,
                            "x_message_id": msg_id,
                        },
                    )
                else:
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.UNKNOWN,
                        error_code=f"SENDGRID_STATUS_{status_code}",
                        error_message="Unexpected response from SendGrid gateway.",
                        raw_response_redacted={"status_code": status_code},
                    )
        except urllib.error.HTTPError as http_err:
            err_body = ""
            try:
                err_body = http_err.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                err_body = ""
            logger.error("SendGrid HTTP Error: status=%s, reason=%s, body=%s", http_err.code, http_err.reason, err_body)
            outcome = ProviderOutcome.REJECTED if 400 <= http_err.code < 500 else ProviderOutcome.UNKNOWN
            return ProviderSubmissionResult(
                outcome=outcome,
                error_code=f"SENDGRID_HTTP_{http_err.code}",
                error_message=f"SendGrid rejected delivery: {http_err.reason}",
                raw_response_redacted={"status_code": http_err.code, "detail": err_body},
            )
        except Exception as exc:
            logger.error("SendGrid Connection Failure: %s", exc)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code="SENDGRID_TIMEOUT",
                error_message=str(exc),
                raw_response_redacted={"exception": exc.__class__.__name__},
            )

    def _dispatch_smtp_fallback(
        self, recipient: str, message_text: str, correlation_id: str
    ) -> ProviderSubmissionResult:
        try:
            subject = f"Your Verification Code — {self.from_name}"
            send_mail(
                subject=subject,
                message=message_text,
                from_email=self.from_email,
                recipient_list=[recipient],
                fail_silently=True,
            )
            provider_ref = f"EMAIL-ACK-{uuid.uuid4().hex[:12].upper()}"
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.ACCEPTED,
                provider_reference_id=provider_ref,
                raw_response_redacted={
                    "gateway": "SMTP_RELAY",
                    "subject": subject,
                    "from_email": self.from_email,
                    "provider_ref": provider_ref,
                },
            )
        except Exception as exc:
            logger.error("Failed to send email via SMTP relay: %s", exc)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code="MAIL_DISPATCH_TIMEOUT",
                error_message=str(exc),
                raw_response_redacted={"exception": exc.__class__.__name__},
            )
