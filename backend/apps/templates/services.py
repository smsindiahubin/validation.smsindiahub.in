import math
import re
from typing import Any, Dict, List, Union

from django.core.exceptions import ValidationError

from apps.templates.models import DltTemplate, TemplateStatus

# Standard GSM 03.38 character set (basic)
GSM_7_BASIC = (
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞ\x1bÆæßÉ"
    " !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ`¿"
    "abcdefghijklmnopqrstuvwxyzäöñüà"
)
GSM_7_EXTENDED = "^{}\\[~]|€"


def is_gsm7(text: str) -> bool:
    """Checks if text contains only GSM 7-bit characters."""
    valid_chars = set(GSM_7_BASIC + GSM_7_EXTENDED)
    return all(c in valid_chars for c in text)


def calculate_sms_segments(text: str) -> Dict[str, Any]:
    """
    Calculates SMS segment count, character count, and encoding type (GSM-7 vs Unicode).
    Enforces TRAI telecom standards.
    """
    if not text:
        return {
            "char_count": 0,
            "is_unicode": False,
            "encoding": "GSM-7",
            "segments": 0,
            "chars_remaining_in_current_segment": 160,
        }

    is_unicode = not is_gsm7(text)
    char_count = len(text)

    if not is_unicode:
        # GSM-7 encoding
        if char_count <= 160:
            segments = 1
            remaining = 160 - char_count
        else:
            segments = math.ceil(char_count / 153)
            remaining = (segments * 153) - char_count
        encoding = "GSM-7"
    else:
        # Unicode (UCS-2) encoding
        if char_count <= 70:
            segments = 1
            remaining = 70 - char_count
        else:
            segments = math.ceil(char_count / 67)
            remaining = (segments * 67) - char_count
        encoding = "Unicode (UCS-2)"

    return {
        "char_count": char_count,
        "is_unicode": is_unicode,
        "encoding": encoding,
        "segments": segments,
        "chars_remaining_in_current_segment": remaining,
    }


PLACEHOLDER_REGEX = r"##var\d*##|\{#var\d*#\}|\{\{[a-zA-Z0-9_]+\}\}|\{[a-zA-Z0-9_]+\}"


def extract_template_placeholders(template_body: str) -> List[str]:
    """
    Extracts placeholders from template body.
    Supports formats:
    - ##var##, ##var1##, ##var2## (SMSIndiaHub custom placeholder format)
    - {#var#}, {#var1#}, {#var2#} (standard TRAI DLT placeholder)
    - {{OTP}}, {{var}} (WhatsApp double-brace placeholder)
    - {otp}, {brand}, {minutes}
    """
    matches = re.findall(PLACEHOLDER_REGEX, template_body)
    return matches


def render_otp_message(template_body: str, otp_code: str) -> str:
    """
    Replaces supported OTP placeholders ({{OTP}}, ##var##, {#var#}, {otp})
    inside a template body with the generated OTP code.
    """
    rendered = template_body or ""
    if re.search(PLACEHOLDER_REGEX, rendered):
        rendered = re.sub(PLACEHOLDER_REGEX, str(otp_code), rendered)
    return rendered


def resolve_otp_message_text(
    tenant: Any,
    channel: str,
    otp_code: str,
    ttl_minutes: int = 5,
    template_id: Any = None,
) -> str:
    """
    Resolves the tenant's active, approved custom message template for the given channel
    and substitutes the generated OTP code, falling back to the platform default.
    """
    channel_upper = (channel or "SMS").upper()

    if tenant and channel_upper == "WHATSAPP":
        try:
            wa_cfg = getattr(tenant, "whatsapp_config", None)
            if wa_cfg and wa_cfg.is_active and wa_cfg.template_body:
                return render_otp_message(wa_cfg.template_body, otp_code)
        except Exception:
            pass

    if tenant and channel_upper == "VOICE":
        try:
            voice_cfg = getattr(tenant, "voice_config", None)
            if voice_cfg and voice_cfg.is_active and voice_cfg.template_body:
                spoken_otp = " ".join(list(str(otp_code)))
                base_script = render_otp_message(voice_cfg.template_body, spoken_otp)
                otp_slot_count = voice_cfg.template_body.count("{{OTP}}")
                repeats = max(1, min(3, int(getattr(voice_cfg, "repeat_count", 1) or 1)))
                if repeats > 1 and otp_slot_count < repeats:
                    remaining_repeats = repeats - max(1, otp_slot_count)
                    repeat_phrase = " ".join(f"I repeat, your code is {spoken_otp}." for _ in range(remaining_repeats))
                    return f"{base_script} {repeat_phrase}"
                return base_script
        except Exception:
            pass

    if tenant:
        tmpl = None
        if template_id:
            req_tpl = str(template_id).strip()
            tmpl = (
                DltTemplate.objects.filter(
                    tenant=tenant,
                    channel=channel_upper,
                    is_active=True,
                    status=TemplateStatus.APPROVED,
                    dlt_template_id=req_tpl,
                ).first()
            )
            if not tmpl:
                try:
                    tmpl = DltTemplate.objects.filter(
                        tenant=tenant,
                        channel=channel_upper,
                        is_active=True,
                        status=TemplateStatus.APPROVED,
                        id=req_tpl,
                    ).first()
                except Exception:
                    tmpl = None
        if not tmpl:
            tmpl = (
                DltTemplate.objects.filter(
                    tenant=tenant,
                    channel=channel_upper,
                    is_active=True,
                    status=TemplateStatus.APPROVED,
                )
                .order_by("-updated_at")
                .first()
            )
        if tmpl and tmpl.template_body:
            return render_otp_message(tmpl.template_body, otp_code)

    return f"Your verification code is: {otp_code}. Valid for {max(1, ttl_minutes)} minutes."


class TemplateService:
    @staticmethod
    def render_template(template: DltTemplate, variables: Union[List[str], Dict[str, Any]]) -> Dict[str, Any]:
        """
        Renders template body with provided variable substitutions.
        Validates placeholder count and computes segment requirements.
        """
        body = template.template_body
        placeholders = extract_template_placeholders(body)

        rendered_text = body

        if isinstance(variables, list):
            # If a single variable (e.g. OTP code) is provided for a template with repeated placeholders,
            # replicate it across all placeholders automatically
            if len(variables) == 1 and len(placeholders) > 1:
                variables = variables * len(placeholders)
            elif len(variables) < len(placeholders):
                raise ValidationError(
                    f"Template requires {len(placeholders)} variables, but only {len(variables)} were provided."
                )
            for val in variables:
                # Replace first occurrence of any placeholder pattern (##var##, {#var#}, {{OTP}}, {named})
                rendered_text = re.sub(PLACEHOLDER_REGEX, str(val), rendered_text, count=1)
        elif isinstance(variables, dict):
            for key, val in variables.items():
                double_pattern = re.compile(rf"\{{\{{{re.escape(str(key))}\}}\}}")
                rendered_text = double_pattern.sub(str(val), rendered_text)
                pattern = re.compile(rf"\{{{re.escape(str(key))}\}}")
                rendered_text = pattern.sub(str(val), rendered_text)
            # Also handle ##var## and {#var#} sequential replacement if 'var' list in dict
            if "vars" in variables and isinstance(variables["vars"], list):
                for val in variables["vars"]:
                    rendered_text = re.sub(r"##var\d*##|\{#var\d*#\}|\{\{[a-zA-Z0-9_]+\}\}", str(val), rendered_text, count=1)

        # Check if unresolved placeholders remain
        remaining_placeholders = extract_template_placeholders(rendered_text)
        if remaining_placeholders:
            raise ValidationError(
                f"Unresolved placeholders remaining in rendered template: {remaining_placeholders}"
            )

        segment_info = calculate_sms_segments(rendered_text)
        return {
            "template_id": str(template.id),
            "dlt_template_id": template.dlt_template_id,
            "sender_header": template.sender_header,
            "rendered_text": rendered_text,
            "segment_info": segment_info,
        }
