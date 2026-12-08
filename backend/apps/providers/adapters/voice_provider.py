import json
import logging
import re
import uuid
from typing import Any, Dict, Optional

import requests
from django.conf import settings

from apps.providers.adapters.base import (
    BaseProviderAdapter,
    ProviderOutcome,
    ProviderSubmissionResult,
)

logger = logging.getLogger(__name__)


class VoiceProviderAdapter(BaseProviderAdapter):
    """
    Outbound IVR Voice Call OTP provider adapter (voice.smsindiahub.in).
    Initiates programmatic voice call with Text-To-Speech (TTS) spoken OTP code
    using the customer tenant's configured Voice User ID, User Token, Plan ID,
    language, voice profile, and spoken OTP script.
    """

    DEFAULT_VOICE_URL = "https://voice.smsindiahub.in/vb-api/v2/broadcasting"
    E164_REGEX = r"^\+[1-9]\d{7,14}$"

    def __init__(self, simulate_fail: bool = False, tenant: Optional[Any] = None, timeout_seconds: float = 15.0):
        self.simulate_fail = simulate_fail
        self.tenant = tenant
        self.timeout_seconds = timeout_seconds

    def _get_voice_config(self):
        if not self.tenant:
            return None
        try:
            from apps.providers.models import TenantVoiceConfig

            return TenantVoiceConfig.objects.filter(tenant=self.tenant, is_active=True).first()
        except Exception:
            return getattr(self.tenant, "voice_config", None)

    @staticmethod
    def _extract_otp_code(message_text: str, metadata: Optional[Dict[str, Any]]) -> str:
        if metadata and metadata.get("otp_code"):
            return str(metadata["otp_code"]).strip()
        num_match = re.search(r"\b(\d{4,10})\b", message_text or "")
        return num_match.group(1) if num_match else ""

    @staticmethod
    def _build_voice_sentence(cfg: Any, otp_code: str, message_text: str) -> str:
        rate = (getattr(cfg, "speech_rate", "SLOW") or "SLOW").strip().upper() if cfg else "SLOW"
        separator = "," if rate == "NORMAL" else ",,,,,"
        spoken_otp = separator.join(list(otp_code)) if otp_code else ""
        if cfg and getattr(cfg, "template_body", "") and "{{OTP}}" in cfg.template_body:
            return cfg.template_body.replace("{{OTP}}", spoken_otp or otp_code)
        if otp_code and otp_code in (message_text or ""):
            return (message_text or "").replace(otp_code, spoken_otp)
        return message_text or ""

    def submit_message(
        self,
        recipient: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ProviderSubmissionResult:
        cleaned_phone = recipient.strip().replace(" ", "").replace("-", "")

        if not re.match(self.E164_REGEX, cleaned_phone):
            logger.warning("Invalid phone recipient for Voice: %s", cleaned_phone)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="INVALID_E164_PHONE",
                error_message="Recipient phone number must follow valid E.164 format.",
                raw_response_redacted={"recipient_rejected": True},
            )

        if self.simulate_fail or cleaned_phone.endswith("00000"):
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.REJECTED,
                error_code="LINE_BUSY_OR_UNREACHABLE",
                error_message="Carrier reported line busy or out of network coverage.",
                raw_response_redacted={"sip_code": 486},
            )

        cfg = self._get_voice_config()
        voice_user_id = (getattr(cfg, "voice_user_id", "") or "").strip() if cfg else ""
        voice_token = (getattr(cfg, "api_key", "") or "").strip() if cfg else ""
        is_mock = (
            not voice_user_id
            or not voice_token
            or voice_user_id.startswith("mock_")
            or "mock" in voice_token.lower()
        )
        if not is_mock:
            return self._dispatch_voice_live(cfg, cleaned_phone, message_text, correlation_id, metadata)

        call_sid = f"CA{uuid.uuid4().hex}"
        return ProviderSubmissionResult(
            outcome=ProviderOutcome.ACCEPTED,
            provider_reference_id=call_sid,
            raw_response_redacted={
                "call_sid": call_sid,
                "status": "QUEUED",
                "direction": "outbound-api",
                "caller_id": cfg.caller_id if cfg else "+918047485001",
                "voice_lang": cfg.voice_lang if cfg else "en-IN",
                "voice_gender": cfg.voice_gender if cfg else "FEMALE",
                "speech_rate": cfg.speech_rate if cfg else "SLOW",
                "repeat_count": cfg.repeat_count if cfg else 2,
                "template_name": cfg.template_name if cfg else "voice_otp_default",
            },
        )

    def _dispatch_voice_live(
        self,
        cfg: Any,
        cleaned_phone: str,
        message_text: str,
        correlation_id: str,
        metadata: Optional[Dict[str, Any]],
    ) -> ProviderSubmissionResult:
        otp_code = self._extract_otp_code(message_text, metadata)
        sentence = self._build_voice_sentence(cfg, otp_code, message_text)

        digits = cleaned_phone.lstrip("+")
        if digits.startswith("91") and len(digits) == 12:
            mobile_number = digits[2:]
            includes_cc = "N"
        elif len(digits) == 10:
            mobile_number = digits
            includes_cc = "N"
        else:
            mobile_number = digits
            includes_cc = "Y"

        lang_code = "HI" if (getattr(cfg, "voice_lang", "en-IN") or "").lower().startswith("hi") else "EN"
        gender_code = "F" if (getattr(cfg, "voice_gender", "FEMALE") or "FEMALE").upper().startswith("F") else "M"
        plan_id = (getattr(cfg, "plan_id", "6") or "6").strip()
        base_url = (
            getattr(cfg, "api_base_url", "")
            or getattr(settings, "VOICE_API_URL", "")
            or self.DEFAULT_VOICE_URL
        ).strip()

        caller_raw = (getattr(cfg, "caller_id", "") or "").strip()
        cli_list = json.dumps([caller_raw]) if caller_raw and not caller_raw.startswith("+918047485001") else "[]"
        speech_rate = (getattr(cfg, "speech_rate", "NORMAL") or "NORMAL").upper()

        params = {
            "userId": cfg.voice_user_id.strip(),
            "userToken": cfg.api_key.strip(),
            "apiType": "tts",
            "ttsType": "normal",
            "speechRate": speech_rate,
            "language": lang_code,
            "voiceGender": gender_code,
            "countryCodeName": "IN",
            "includesCountryCode": includes_cc,
            "sentence": sentence,
            "contacts": json.dumps([{"mobile": mobile_number}]),
            "cli": cli_list,
            "callback_url": "",
            "route": "transactional",
            "inputWaitTime": "0",
            "planId": plan_id,
            "planType": "A",
            "extraParameters": "{}",
            "extraParametersIndex": "N",
        }

        try:
            response = requests.get(base_url, params=params, timeout=self.timeout_seconds)
            raw_text = (response.text or "").strip()
            try:
                res_data = response.json()
            except Exception:
                res_data = {"raw_response": raw_text}

            if not isinstance(res_data, dict):
                res_data = {"raw_response": str(res_data)}

            redacted = {
                k: v
                for k, v in res_data.items()
                if k.lower() not in ("usertoken", "token", "password", "apikey", "sentence")
            }
            redacted.update(
                {
                    "gateway": "VOICE_SMSINDIAHUB_LIVE",
                    "caller_id": cfg.caller_id,
                    "voice_lang": cfg.voice_lang,
                    "voice_gender": cfg.voice_gender,
                    "speech_rate": cfg.speech_rate,
                    "repeat_count": cfg.repeat_count,
                    "template_name": cfg.template_name,
                }
            )

            if 200 <= response.status_code < 300:
                status_val = str(res_data.get("status", "")).lower()
                success_val = res_data.get("success")
                err_val = res_data.get("error")
                if status_val in ("error", "failed", "failure") or success_val is False:
                    err_msg = str(
                        res_data.get("message")
                        or res_data.get("error")
                        or raw_text
                        or "Voice IVR gateway rejected request."
                    )[:250]
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.REJECTED,
                        error_code=str(res_data.get("code") or "VOICE_GATEWAY_REJECTED"),
                        error_message=err_msg,
                        raw_response_redacted=redacted,
                    )
                nested_data = res_data.get("data") if isinstance(res_data.get("data"), dict) else {}
                call_sid = (
                    res_data.get("broadcastId")
                    or res_data.get("requestId")
                    or res_data.get("jobId")
                    or res_data.get("id")
                    or nested_data.get("id")
                    or f"CA{uuid.uuid4().hex[:16]}"
                )
                if err_val and status_val not in ("success", "ok", "queued") and success_val is not True:
                    return ProviderSubmissionResult(
                        outcome=ProviderOutcome.REJECTED,
                        error_code="VOICE_GATEWAY_ERROR",
                        error_message=str(err_val)[:250],
                        raw_response_redacted=redacted,
                    )
                return ProviderSubmissionResult(
                    outcome=ProviderOutcome.ACCEPTED,
                    provider_reference_id=str(call_sid),
                    raw_response_redacted=redacted,
                )

            outcome = ProviderOutcome.UNKNOWN if response.status_code >= 500 else ProviderOutcome.REJECTED
            return ProviderSubmissionResult(
                outcome=outcome,
                error_code=f"VOICE_HTTP_{response.status_code}",
                error_message=raw_text[:250] or f"Voice gateway returned HTTP {response.status_code}",
                raw_response_redacted=redacted,
            )

        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as exc:
            logger.warning("Voice gateway timeout/network error for %s: %s", correlation_id, exc)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code="VOICE_GATEWAY_UNREACHABLE",
                error_message=f"Voice gateway connection failed: {str(exc)[:200]}",
                raw_response_redacted={"gateway": "VOICE_SMSINDIAHUB_LIVE", "network_error": True},
            )
        except Exception as exc:
            logger.exception("Unexpected error dispatching Voice OTP %s", correlation_id)
            return ProviderSubmissionResult(
                outcome=ProviderOutcome.UNKNOWN,
                error_code="VOICE_DISPATCH_ERROR",
                error_message=str(exc)[:200],
                raw_response_redacted={"gateway": "VOICE_SMSINDIAHUB_LIVE", "exception": exc.__class__.__name__},
            )
