import html
import json
import logging
import re
import urllib.error
import urllib.request
import uuid
from email.utils import formataddr, parseaddr
from typing import Any, Dict, Optional

from django.core.mail import EmailMultiAlternatives, get_connection, send_mail

from apps.providers.adapters.base import (
    BaseProviderAdapter,
    ProviderOutcome,
    ProviderSubmissionResult,
)
from apps.providers.models import EmailProviderType

logger = logging.getLogger(__name__)


class EmailProviderAdapter(BaseProviderAdapter):
    """
    Unified multi-provider transactional Email OTP adapter supporting:
      - SENDGRID (SendGrid Web API v3)
      - ZEPTOMAIL (Zoho ZeptoMail REST API v1.1 - .in / .com)
      - BREVO (Brevo SMTP/Transactional REST API v3)
      - RESEND (Resend REST API)
      - MANDRILL (Mailchimp Transactional / Mandrill API v1.0)
      - GMAIL (Google Workspace / Gmail App Password SMTP TLS)
      - CUSTOM_SMTP (Amazon SES SMTP or any external SMTP TLS/SSL server)
    Falls back to Django's configured platform SMTP relay when no active tenant key is set.
    """

    EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    SENDGRID_API_URL = "https://api.sendgrid.com/v3/mail/send"
    BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
    RESEND_API_URL = "https://api.resend.com/emails"
    MANDRILL_SEND_URL = "https://mandrillapp.com/api/1.0/messages/send.json"
    MANDRILL_TEMPLATE_URL = "https://mandrillapp.com/api/1.0/messages/send-template.json"

    def __init__(
        self,
        from_email: Optional[str] = None,
        from_name: str = "SMSIndiaHub Auth",
        api_key: Optional[str] = None,
        tenant: Optional[Any] = None,
        simulate_fail: bool = False,
        provider_name: Optional[str] = None,
        template_id: Optional[str] = None,
        template_name: Optional[str] = None,
        subject: Optional[str] = None,
        reply_to_email: Optional[str] = None,
        contact_number: Optional[str] = None,
        provider_region: Optional[str] = None,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        smtp_username: Optional[str] = None,
        smtp_use_tls: Optional[bool] = None,
    ):
        from django.conf import settings

        _, parsed_default = parseaddr(getattr(settings, "DEFAULT_FROM_EMAIL", "support@cwtipl.com"))
        self.from_email = (from_email or "").strip() or parsed_default or "support@cwtipl.com"
        self.from_name = (from_name or "SMSIndiaHub Auth").strip()
        self.provider_name = (provider_name or EmailProviderType.SENDGRID).strip().upper()
        self.api_key = (api_key or "").strip() if api_key else None
        self.template_id = (template_id or "").strip()
        self.template_name = (template_name or "SMSINDIAHUB emails").strip()
        self.subject = (subject or "").strip()
        self.reply_to_email = (reply_to_email or "").strip()
        self.contact_number = (contact_number or "").strip()
        self.provider_region = (provider_region or "in").strip().lower()
        self.smtp_host = (smtp_host or "").strip()
        self.smtp_port = int(smtp_port or 587)
        self.smtp_username = (smtp_username or "").strip()
        self.smtp_use_tls = True if smtp_use_tls is None else bool(smtp_use_tls)
        self.tenant = tenant
        self.simulate_fail = simulate_fail

        # Load tenant's active Email provider configuration cleanly (never leaks platform SENDGRID_API_KEY)
        if self.tenant and hasattr(self.tenant, "email_config"):
            try:
                cfg = getattr(self.tenant, "email_config", None)
                if cfg and cfg.is_active:
                    if not provider_name:
                        self.provider_name = (cfg.provider_name or EmailProviderType.SENDGRID).strip().upper()
                    if not self.api_key:
                        secret_val = cfg.get_provider_secret(self.provider_name)
                        if secret_val:
                            self.api_key = secret_val
                    if not from_email and cfg.from_email:
                        self.from_email = cfg.from_email.strip()
                    if from_name == "SMSIndiaHub Auth" and cfg.from_name:
                        self.from_name = cfg.from_name.strip()
                    if template_id is None and getattr(cfg, "template_id", ""):
                        self.template_id = str(cfg.template_id).strip()
                    if template_name is None and getattr(cfg, "template_name", ""):
                        self.template_name = str(cfg.template_name).strip()
                    if subject is None and getattr(cfg, "subject", ""):
                        self.subject = str(cfg.subject).strip()
                    if reply_to_email is None and getattr(cfg, "reply_to_email", ""):
                        self.reply_to_email = str(cfg.reply_to_email or "").strip()
                    if contact_number is None and getattr(cfg, "contact_number", ""):
                        self.contact_number = str(cfg.contact_number or "").strip()
                    if provider_region is None and getattr(cfg, "provider_region", ""):
                        self.provider_region = str(cfg.provider_region or "in").strip().lower()
                    if smtp_host is None and getattr(cfg, "smtp_host", ""):
                        self.smtp_host = str(cfg.smtp_host or "").strip()
                    if smtp_port is None and getattr(cfg, "smtp_port", None):
                        self.smtp_port = int(cfg.smtp_port)
                    if smtp_username is None and getattr(cfg, "smtp_username", ""):
                        self.smtp_username = str(cfg.smtp_username or "").strip()
                    if smtp_use_tls is None:
                        self.smtp_use_tls = bool(getattr(cfg, "smtp_use_tls", True))
            except Exception:
                pass

        if not self.api_key and self.tenant is None:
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
                error_code=f"{self.provider_name}_HANDSHAKE_FAILED",
                error_message="Upstream email gateway rejected connection.",
                raw_response_redacted={"status_code": 401},
            )

        # 2. Dispatch via selected Email provider when credentials are configured
        prov = (self.provider_name or EmailProviderType.SENDGRID).strip().upper()
        has_secret = bool(self.api_key and self.api_key.strip() and "mock_initial_key" not in self.api_key)

        if has_secret:
            if prov == EmailProviderType.SENDGRID and (
                self.api_key.startswith("SG.") or self.api_key.startswith("SG_MOCK")
            ):
                return self._dispatch_sendgrid(cleaned_email, message_text, correlation_id, metadata=metadata)
            if prov == EmailProviderType.ZEPTOMAIL:
                return self._dispatch_zeptomail(cleaned_email, message_text, correlation_id, metadata=metadata)
            if prov == EmailProviderType.BREVO:
                return self._dispatch_brevo(cleaned_email, message_text, correlation_id, metadata=metadata)
            if prov == EmailProviderType.RESEND:
                return self._dispatch_resend(cleaned_email, message_text, correlation_id, metadata=metadata)
            if prov == EmailProviderType.MANDRILL:
                return self._dispatch_mandrill(cleaned_email, message_text, correlation_id, metadata=metadata)
            if prov in (EmailProviderType.GMAIL, EmailProviderType.CUSTOM_SMTP):
                return self._dispatch_custom_smtp(cleaned_email, message_text, correlation_id, metadata=metadata)

        # 3. Fallback to standard Django mail relay / platform SMTP
        return self._dispatch_smtp_fallback(cleaned_email, message_text, correlation_id)

    @staticmethod
    def _extract_otp_code(message_text: str, metadata: Optional[Dict[str, Any]]) -> str:
        if metadata and metadata.get("otp_code"):
            return str(metadata["otp_code"]).strip()
        num_match = re.search(r"\b(\d{4,10})\b", message_text or "")
        return num_match.group(1) if num_match else ""

    @staticmethod
    def _clean_header(val: str) -> str:
        return re.sub(r"[\r\n]+", " ", str(val or "")).strip()

    def _resolved_subject(self, metadata: Optional[Dict[str, Any]] = None) -> str:
        meta_subj = (metadata or {}).get("subject") if metadata else ""
        subj = self._clean_header(meta_subj or self.subject)
        return subj or f"Your Verification Code — {self._clean_header(self.from_name)}"

    def _build_html_body(self, message_text: str, otp_code: str = "") -> str:
        safe_brand = html.escape(self._clean_header(self.from_name) or "SMSIndiaHub Auth")
        safe_msg = html.escape(message_text or "").replace("\n", "<br/>")
        footer_extra = ""
        if self.contact_number:
            footer_extra = f'<p style="margin:8px 0 0;color:#64748b;font-size:12px;">Support: {html.escape(self.contact_number)}</p>'
        otp_block = ""
        if otp_code:
            otp_block = (
                f'<div style="margin:18px 0;padding:14px 18px;background:#f8fafc;border:1px solid #cbd5e1;'
                f'border-radius:8px;text-align:center;">'
                f'<span style="font-family:monospace;font-size:26px;font-weight:700;letter-spacing:6px;color:#0f172a;">'
                f'{html.escape(otp_code)}</span></div>'
            )
        return (
            '<div style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Arial,sans-serif;'
            'max-width:540px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;background:#ffffff;">'
            f'<div style="font-size:15px;font-weight:700;color:#0f172a;margin-bottom:12px;">{safe_brand}</div>'
            f'<p style="margin:0;color:#334155;font-size:14px;line-height:1.6;">{safe_msg}</p>'
            f"{otp_block}"
            f"{footer_extra}"
            '</div>'
        )

    def _is_mock_secret(self) -> bool:
        key_lower = (self.api_key or "").lower()
        return "mock" in key_lower or (self.api_key or "").startswith("SG_MOCK")

    def _mock_result(self, gateway_name: str, subject: str, recipient: str) -> ProviderSubmissionResult:
        prefix = "SG" if self.provider_name == EmailProviderType.SENDGRID else self.provider_name[:4]
        provider_ref = f"{prefix}-{uuid.uuid4().hex[:14].upper()}"
        logger.info("%s Mock Dispatch: to=%s, from=%s", gateway_name, recipient, self.from_email)
        return ProviderSubmissionResult(
            outcome=ProviderOutcome.ACCEPTED,
            provider_reference_id=provider_ref,
            raw_response_redacted={
                "gateway": gateway_name,
                "provider_name": self.provider_name,
                "subject": subject,
                "from_email": self.from_email,
                "from_name": self.from_name,
                "template_id": self.template_id,
                "provider_ref": provider_ref,
                "status_code": 202,
            },
        )

    def _post_json(
        self,
        url: str,
        payload: Dict[str, Any],
        headers: Dict[str, str],
        gateway_name: str,
        fallback_ref: str,
        id_header: str = "X-Message-Id",
        id_extractor=None,
    ) -> ProviderSubmissionResult:
        req_data = json.dumps(payload).encode("utf-8")
        req_headers = {"Content-Type": "application/json", "User-Agent": "SMSIndiaHub-OTP-Validator/2.5", **headers}
        req = urllib.request.Request(url, data=req_data, headers=req_headers, method="POST")

        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                status_code = response.status
                raw_resp = response.read().decode("utf-8", errors="ignore")
                parsed_resp: Dict[str, Any] = {}
                try:
                    decoded = json.loads(raw_resp) if raw_resp else {}
                    if isinstance(decoded, dict):
                        parsed_resp = decoded
                    elif isinstance(decoded, list) and decoded and isinstance(decoded[0], dict):
                        parsed_resp = decoded[0]
                except Exception:
                    parsed_resp = {}

                # Mandrill returns HTTP 200 with status="rejected" or "invalid" inside payload
                if str(parsed_resp.get("status", "")).lower() in ("rejected", "invalid", "error"):
                    err_reason = str(parsed_resp.get("reject_reason") or parsed_resp.get("message") or raw_resp)[:250]
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.REJECTED,
                        error_code=f"{self.provider_name}_REJECTED",
                        error_message=err_reason or f"{self.provider_name} rejected recipient.",
                        raw_response_redacted={"gateway": gateway_name, "status_code": status_code, "detail": err_reason},
                    )

                msg_id = (
                    (id_extractor(parsed_resp) if id_extractor else None)
                    or response.headers.get(id_header)
                    or parsed_resp.get("id")
                    or parsed_resp.get("messageId")
                    or parsed_resp.get("request_id")
                    or fallback_ref
                )
                if 200 <= status_code < 300:
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.ACCEPTED,
                        provider_reference_id=str(msg_id),
                        raw_response_redacted={
                            "gateway": gateway_name,
                            "provider_name": self.provider_name,
                            "status_code": status_code,
                            "from_email": self.from_email,
                            "message_id": str(msg_id),
                        },
                    )
                return ProviderSubmissionResult(
                    outcome=ProviderOutcome.UNKNOWN,
                    error_code=f"{self.provider_name}_STATUS_{status_code}",
                    error_message=f"Unexpected response status {status_code} from {self.provider_name}.",
                    raw_response_redacted={"gateway": gateway_name, "status_code": status_code},
                )
        except urllib.error.HTTPError as http_err:
            err_body = ""
            try:
                err_body = http_err.read().decode("utf-8", errors="ignore")[:300]
            except Exception:
                err_body = ""
            logger.error("%s HTTP Error: status=%s, reason=%s, body=%s", gateway_name, http_err.code, http_err.reason, err_body)
            outcome = ProviderOutcome.REJECTED if 400 <= http_err.code < 500 else ProviderOutcome.UNKNOWN
            return ProviderSubmissionResult(
                outcome=outcome,
                error_code=f"{self.provider_name}_HTTP_{http_err.code}",
                error_message=f"{self.provider_name} rejected delivery ({http_err.code}): {err_body or http_err.reason}"[:250],
                raw_response_redacted={"gateway": gateway_name, "status_code": http_err.code, "detail": err_body},
            )
        except Exception as exc:
            logger.error("%s Connection Failure: %s", gateway_name, exc)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code=f"{self.provider_name}_TIMEOUT",
                error_message=str(exc),
                raw_response_redacted={"gateway": gateway_name, "exception": exc.__class__.__name__},
            )

    def _dispatch_sendgrid(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        from django.conf import settings

        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result("SENDGRID_MOCK_API_V3", subject, recipient)

        otp_code = self._extract_otp_code(message_text, metadata)
        sendgrid_url = getattr(settings, "SENDGRID_API_URL", "") or self.SENDGRID_API_URL
        html_body = self._build_html_body(message_text, otp_code)

        personalization: Dict[str, Any] = {"to": [{"email": recipient}]}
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
            "content": [{"type": "text/html", "value": html_body}],
            "tracking_settings": {
                "click_tracking": {"enable": False, "enable_text": False},
                "open_tracking": {"enable": False},
            },
            "custom_args": {"correlation_id": correlation_id},
        }
        if self.reply_to_email:
            payload["reply_to"] = {"email": self._clean_header(self.reply_to_email)}
        if self.template_id and self.template_id.startswith("d-"):
            payload["template_id"] = self.template_id

        return self._post_json(
            sendgrid_url,
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
            "SENDGRID_WEB_API_V3",
            f"SG-{uuid.uuid4().hex[:14].upper()}",
        )

    def _dispatch_zeptomail(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result("ZEPTOMAIL_MOCK", subject, recipient)

        otp_code = self._extract_otp_code(message_text, metadata)
        domain = "com" if self.provider_region == "com" else "in"
        token = self.api_key.strip()
        auth_val = token if token.lower().startswith("zoho-enczapikey") else f"Zoho-enczapikey {token}"

        payload: Dict[str, Any] = {
            "from": {"address": self.from_email, "name": self.from_name},
            "to": [{"email_address": {"address": recipient}}],
        }
        if self.reply_to_email:
            payload["reply_to"] = [{"address": self._clean_header(self.reply_to_email)}]

        if self.template_id:
            url = f"https://api.zeptomail.{domain}/v1.1/email/template"
            payload["template_key"] = self.template_id
            payload["merge_info"] = {
                "otp": otp_code,
                "OTP": otp_code,
                "code": otp_code,
                "CODE": otp_code,
                "body": message_text,
                "subject": subject,
            }
        else:
            url = f"https://api.zeptomail.{domain}/v1.1/email"
            payload["subject"] = subject
            payload["textbody"] = message_text
            payload["htmlbody"] = self._build_html_body(message_text, otp_code)

        return self._post_json(
            url,
            payload,
            {"Authorization": auth_val},
            "ZEPTOMAIL_LIVE_API",
            f"ZEPTO-{uuid.uuid4().hex[:14].upper()}",
        )

    def _dispatch_brevo(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result("BREVO_MOCK", subject, recipient)

        otp_code = self._extract_otp_code(message_text, metadata)
        payload: Dict[str, Any] = {
            "sender": {"email": self.from_email, "name": self.from_name},
            "to": [{"email": recipient}],
            "subject": subject,
        }
        if self.reply_to_email:
            payload["replyTo"] = {"email": self._clean_header(self.reply_to_email)}

        if self.template_id and self.template_id.isdigit():
            payload["templateId"] = int(self.template_id)
            payload["params"] = {
                "otp": otp_code,
                "OTP": otp_code,
                "code": otp_code,
                "CODE": otp_code,
                "body": message_text,
            }
        else:
            payload["textContent"] = message_text
            payload["htmlContent"] = self._build_html_body(message_text, otp_code)

        return self._post_json(
            self.BREVO_API_URL,
            payload,
            {"api-key": self.api_key},
            "BREVO_LIVE_V3",
            f"BREVO-{uuid.uuid4().hex[:14].upper()}",
        )

    def _dispatch_resend(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result("RESEND_MOCK", subject, recipient)

        otp_code = self._extract_otp_code(message_text, metadata)
        payload: Dict[str, Any] = {
            "from": formataddr((self._clean_header(self.from_name), self.from_email)),
            "to": [recipient],
            "subject": subject,
            "text": message_text,
            "html": self._build_html_body(message_text, otp_code),
        }
        if self.reply_to_email:
            payload["reply_to"] = self._clean_header(self.reply_to_email)

        return self._post_json(
            self.RESEND_API_URL,
            payload,
            {"Authorization": f"Bearer {self.api_key}"},
            "RESEND_LIVE_API",
            f"RESEND-{uuid.uuid4().hex[:14].upper()}",
        )

    def _dispatch_mandrill(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result("MANDRILL_MOCK", subject, recipient)

        otp_code = self._extract_otp_code(message_text, metadata)
        msg_obj: Dict[str, Any] = {
            "from_email": self.from_email,
            "from_name": self.from_name,
            "to": [{"email": recipient, "type": "to"}],
            "subject": subject,
            "text": message_text,
            "html": self._build_html_body(message_text, otp_code),
            "track_opens": False,
            "track_clicks": False,
        }
        if self.reply_to_email:
            msg_obj["headers"] = {"Reply-To": self._clean_header(self.reply_to_email)}

        if self.template_id:
            url = self.MANDRILL_TEMPLATE_URL
            msg_obj["global_merge_vars"] = [
                {"name": "OTP", "content": otp_code},
                {"name": "otp", "content": otp_code},
                {"name": "code", "content": otp_code},
                {"name": "body", "content": message_text},
            ]
            payload: Dict[str, Any] = {
                "key": self.api_key,
                "template_name": self.template_id,
                "template_content": [],
                "message": msg_obj,
            }
        else:
            url = self.MANDRILL_SEND_URL
            payload = {"key": self.api_key, "message": msg_obj}

        return self._post_json(
            url,
            payload,
            {},
            "MANDRILL_LIVE_API",
            f"MANDRILL-{uuid.uuid4().hex[:14].upper()}",
            id_extractor=lambda d: d.get("_id"),
        )

    def _dispatch_custom_smtp(
        self, recipient: str, message_text: str, correlation_id: str, metadata: Optional[Dict[str, Any]] = None
    ) -> ProviderSubmissionResult:
        subject = self._resolved_subject(metadata)
        if self._is_mock_secret():
            return self._mock_result(f"{self.provider_name}_MOCK_SMTP", subject, recipient)

        host = "smtp.gmail.com" if self.provider_name == EmailProviderType.GMAIL else self.smtp_host
        port = 587 if self.provider_name == EmailProviderType.GMAIL else int(self.smtp_port or 587)
        username = (self.smtp_username or self.from_email).strip()
        use_ssl = port == 465 or (not self.smtp_use_tls and port != 587)
        use_tls = False if use_ssl else bool(self.smtp_use_tls)

        if not host or not username:
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code=f"{self.provider_name}_CONFIG_INCOMPLETE",
                error_message="SMTP host and username are required for SMTP delivery.",
                raw_response_redacted={"gateway": f"{self.provider_name}_SMTP"},
            )

        otp_code = self._extract_otp_code(message_text, metadata)
        html_body = self._build_html_body(message_text, otp_code)
        from_header = formataddr((self._clean_header(self.from_name), self.from_email))

        try:
            connection = get_connection(
                backend="django.core.mail.backends.smtp.EmailBackend",
                host=host,
                port=port,
                username=username,
                password=self.api_key,
                use_tls=use_tls,
                use_ssl=use_ssl,
                timeout=10,
                fail_silently=False,
            )
            msg = EmailMultiAlternatives(
                subject=subject,
                body=message_text,
                from_email=from_header,
                to=[recipient],
                reply_to=[self._clean_header(self.reply_to_email)] if self.reply_to_email else None,
                connection=connection,
            )
            msg.attach_alternative(html_body, "text/html")
            msg.send(fail_silently=False)
            provider_ref = f"SMTP-{uuid.uuid4().hex[:14].upper()}"
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.ACCEPTED,
                provider_reference_id=provider_ref,
                raw_response_redacted={
                    "gateway": f"{self.provider_name}_LIVE_SMTP",
                    "provider_name": self.provider_name,
                    "host": host,
                    "port": port,
                    "from_email": self.from_email,
                    "provider_ref": provider_ref,
                },
            )
        except Exception as exc:
            logger.error("%s SMTP dispatch failed (%s:%s): %s", self.provider_name, host, port, exc)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code=f"{self.provider_name}_SMTP_ERROR",
                error_message=f"{self.provider_name} SMTP error: {str(exc)}"[:250],
                raw_response_redacted={"gateway": f"{self.provider_name}_LIVE_SMTP", "host": host, "port": port},
            )

    def _dispatch_smtp_fallback(
        self, recipient: str, message_text: str, correlation_id: str
    ) -> ProviderSubmissionResult:
        try:
            subject = self._resolved_subject()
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
