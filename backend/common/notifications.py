import html
import logging
from datetime import timedelta
from decimal import Decimal
from email.utils import parseaddr
from typing import List, Optional, Tuple

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

logger = logging.getLogger(__name__)


def mask_secret_value(secret: str, visible_prefix: int = 6, visible_suffix: int = 4) -> str:
    """Returns a safely redacted representation of an API key or secret token."""
    clean = (secret or "").strip()
    if not clean:
        return ""
    if len(clean) <= visible_prefix + visible_suffix:
        return f"{clean[:2]}***"
    return f"{clean[:visible_prefix]}...{clean[-visible_suffix:]}"


def get_support_details() -> dict:
    return {
        "email": getattr(settings, "PLATFORM_SUPPORT_EMAIL", "support@smsindiahub.in"),
        "phone": getattr(settings, "PLATFORM_SUPPORT_PHONE", "+91 8305781001"),
        "portal_url": getattr(settings, "PLATFORM_PORTAL_URL", "https://validation.smsindiahub.in"),
    }


def _send_via_sendgrid_rest(
    *,
    sendgrid_api_key: str,
    sender_email: str,
    recipient: str,
    bcc_list: List[str],
    subject: str,
    text_body: str,
    html_body: Optional[str],
) -> bool:
    """Direct HTTPS fallback to SendGrid v3 REST API when the sendgrid SDK is unavailable."""
    try:
        import requests as http_requests

        personalization: dict = {"to": [{"email": recipient}]}
        if bcc_list:
            personalization["bcc"] = [{"email": addr} for addr in bcc_list]
        content = [{"type": "text/plain", "value": text_body}]
        if html_body:
            content.append({"type": "text/html", "value": html_body})
        sg_url = getattr(settings, "SENDGRID_API_URL", "") or "https://api.sendgrid.com/v3/mail/send"
        resp = http_requests.post(
            sg_url,
            json={
                "personalizations": [personalization],
                "from": {"email": sender_email},
                "subject": subject,
                "content": content,
            },
            headers={
                "Authorization": f"Bearer {sendgrid_api_key}",
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        if 200 <= resp.status_code < 300:
            logger.info(
                "Notification email sent via SendGrid REST: from='%s' to='%s' status=%s",
                sender_email,
                recipient,
                resp.status_code,
            )
            return True
        logger.error(
            "SendGrid REST returned status %s for '%s' from='%s' to='%s' body=%s",
            resp.status_code,
            subject,
            sender_email,
            recipient,
            resp.text[:300],
        )
        return False
    except Exception as rest_exc:
        logger.error(
            "SendGrid REST dispatch failed for '%s' from='%s' to='%s': %s",
            subject,
            sender_email,
            recipient,
            str(rest_exc),
        )
        return False


def send_platform_email(
    *,
    to_email: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> bool:
    """
    Centralized email dispatcher using Django configured mail backend.
    Never logs passwords or OTP values.
    """
    recipient = (to_email or "").strip().lower()
    if not recipient or "@" not in recipient:
        return False

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "support@cwtipl.com")
    _, pure_from_email = parseaddr(from_email)
    sender_email = pure_from_email or "support@cwtipl.com"
    admin_replica_raw = getattr(settings, "ADMIN_NOTIFICATION_EMAIL", "info@smsindiahub.in") or ""
    _, pure_admin_email = parseaddr(admin_replica_raw)
    admin_bcc = pure_admin_email.strip().lower() if pure_admin_email else ""
    bcc_list = [admin_bcc] if (admin_bcc and "@" in admin_bcc and admin_bcc != recipient) else []
    sendgrid_api_key = (getattr(settings, "SENDGRID_API_KEY", "") or "").strip()
    email_backend = getattr(settings, "EMAIL_BACKEND", "")

    if (
        sendgrid_api_key
        and "locmem" not in email_backend
        and "dummy" not in email_backend
    ):
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Bcc, Content, Mail

            sg_message = Mail(
                from_email=sender_email,
                to_emails=recipient,
                subject=subject,
                plain_text_content=Content("text/plain", text_body),
                html_content=Content("text/html", html_body) if html_body else None,
            )
            for bcc_addr in bcc_list:
                sg_message.add_bcc(Bcc(bcc_addr))
            sg_client = SendGridAPIClient(sendgrid_api_key)
            response = sg_client.send(sg_message)
            status_code = getattr(response, "status_code", 0)
            if 200 <= int(status_code) < 300:
                logger.info(
                    "Notification email sent via SendGrid: from='%s' to='%s' bcc='%s' subject='%s' status=%s",
                    sender_email,
                    recipient,
                    ",".join(bcc_list),
                    subject,
                    status_code,
                )
                return True
            logger.error(
                "SendGrid returned non-2xx status %s for '%s' from='%s' to='%s' body=%s",
                status_code,
                subject,
                sender_email,
                recipient,
                getattr(response, "body", b""),
            )
            if not getattr(settings, "EMAIL_HOST", ""):
                return False
        except ImportError:
            sent = _send_via_sendgrid_rest(
                sendgrid_api_key=sendgrid_api_key,
                sender_email=sender_email,
                recipient=recipient,
                bcc_list=bcc_list,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )
            if sent or not getattr(settings, "EMAIL_HOST", ""):
                return sent
        except Exception as exc:
            err_body = getattr(exc, "body", "")
            logger.error(
                "SendGrid dispatch failed for '%s' from='%s' to='%s': %s %s",
                subject,
                sender_email,
                recipient,
                str(exc),
                err_body,
            )
            if not getattr(settings, "EMAIL_HOST", ""):
                return False

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=sender_email,
            to=[recipient],
            bcc=bcc_list or None,
        )
        if html_body:
            msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
        logger.info("Notification email sent: subject='%s' to='%s'", subject, recipient)
        return True
    except Exception as exc:
        logger.warning("Failed sending notification email '%s' to '%s': %s", subject, recipient, str(exc))
        return False


def _render_email_template(
    *,
    badge: str,
    accent_color: str,
    title: str,
    greeting: str,
    intro: str,
    rows: List[Tuple[str, str]],
    highlight_label: Optional[str] = None,
    highlight_value: Optional[str] = None,
    cta_url: Optional[str] = None,
    cta_label: Optional[str] = None,
    extra_sections: Optional[List[Tuple[str, List[Tuple[str, str]]]]] = None,
    footer_note: Optional[str] = None,
) -> str:
    """Renders a responsive, XSS-safe transactional HTML email template."""
    support = get_support_details()
    e = html.escape

    rows_html = "".join(
        f'<tr><td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#475569;font-size:13px;font-weight:600;width:38%;">{e(k)}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #e2e8f0;color:#0f172a;font-size:13px;font-family:Consolas,Monaco,monospace;word-break:break-all;">{e(v)}</td></tr>'
        for k, v in rows
    )

    highlight_html = ""
    if highlight_value:
        lbl = f'<div style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:#475569;margin-bottom:6px;">{e(highlight_label or "")}</div>' if highlight_label else ""
        highlight_html = (
            f'<div style="margin:18px 0;padding:18px;border-radius:10px;background:#f8fafc;border:2px dashed {accent_color};text-align:center;">'
            f'{lbl}<div style="font-size:28px;font-weight:800;letter-spacing:6px;color:#0f172a;font-family:Consolas,Monaco,monospace;">{e(highlight_value)}</div></div>'
        )

    sections_html = ""
    for sec_title, sec_rows in (extra_sections or []):
        sec_inner = "".join(
            f'<tr><td style="padding:5px 0;color:#475569;font-size:12px;width:36%;font-weight:600;">{e(k)}</td>'
            f'<td style="padding:5px 0;color:#0f172a;font-size:12px;font-family:Consolas,Monaco,monospace;">{e(v)}</td></tr>'
            for k, v in sec_rows
        )
        sections_html += (
            f'<div style="margin-top:16px;padding:12px 14px;border-radius:8px;background:#f8fafc;border:1px solid #e2e8f0;">'
            f'<div style="font-size:11px;font-weight:700;text-transform:uppercase;color:#334155;margin-bottom:6px;">{e(sec_title)}</div>'
            f'<table role="presentation" style="width:100%;border-collapse:collapse;">{sec_inner}</table></div>'
        )

    cta_html = ""
    if cta_url and cta_label:
        cta_html = (
            f'<div style="margin:20px 0 8px 0;">'
            f'<a href="{e(cta_url)}" style="display:inline-block;padding:10px 20px;border-radius:8px;background:{accent_color};color:#ffffff;font-size:13px;font-weight:700;text-decoration:none;">{e(cta_label)}</a></div>'
        )

    note_html = f'<p style="margin:14px 0 0 0;font-size:12px;color:#64748b;line-height:1.5;">{e(footer_note)}</p>' if footer_note else ""

    return (
        f'<!DOCTYPE html><html><body style="margin:0;padding:24px;background:#f1f5f9;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif;">'
        f'<div style="max-width:600px;margin:0 auto;background:#ffffff;border-radius:12px;overflow:hidden;border:1px solid #e2e8f0;">'
        f'<div style="padding:20px 24px;background:#0f172a;color:#ffffff;">'
        f'<span style="display:inline-block;padding:3px 10px;border-radius:999px;background:{accent_color};color:#ffffff;font-size:10px;font-weight:700;letter-spacing:0.8px;text-transform:uppercase;">{e(badge)}</span>'
        f'<h1 style="margin:10px 0 0 0;font-size:18px;font-weight:700;color:#ffffff;">{e(title)}</h1></div>'
        f'<div style="padding:24px;">'
        f'<p style="margin:0 0 10px 0;font-size:14px;font-weight:600;color:#0f172a;">{e(greeting)}</p>'
        f'<p style="margin:0 0 16px 0;font-size:13px;color:#334155;line-height:1.6;">{e(intro)}</p>'
        f'{highlight_html}'
        f'<table role="presentation" style="width:100%;border-collapse:collapse;border:1px solid #e2e8f0;border-radius:8px;">{rows_html}</table>'
        f'{sections_html}{cta_html}{note_html}</div>'
        f'<div style="padding:14px 24px;background:#f8fafc;border-top:1px solid #e2e8f0;font-size:11px;color:#64748b;">'
        f'Support Helpline: {e(support["phone"])} &bull; Support Email: {e(support["email"])} &bull; {e(support["portal_url"])}'
        f'</div></div></body></html>'
    )


def send_account_created_email(*, user, tenant, raw_password: str) -> bool:
    """
    Sends onboarding credentials, dedicated Account Manager contact details,
    and platform Support contact details to newly created customer users.
    """
    support = get_support_details()
    mgr_name = "Platform Account Desk"
    mgr_phone = support["phone"]
    mgr_email = support["email"]

    if tenant.assigned_team:
        mgr_name = tenant.assigned_team.name or mgr_name
        mgr_phone = tenant.assigned_team.phone or support["phone"]
        mgr_email = tenant.assigned_team.email or support["email"]
    elif tenant.manager_name:
        mgr_name = tenant.manager_name

    renewal_str = (
        tenant.account_renewal_date.isoformat()
        if tenant.account_renewal_date
        else (tenant.created_at.date() + timedelta(days=365)).isoformat()
    )

    subject = f"Welcome to SMSIndiaHub — Account Created ({tenant.company_name or tenant.name})"
    text_body = (
        f"Hello {user.first_name or tenant.name},\n\n"
        f"Your organization account on {support['portal_url']} has been created.\n\n"
        f"LOGIN CREDENTIALS:\n"
        f"  Portal URL : {support['portal_url']}\n"
        f"  User ID    : {user.email}\n"
        f"  Password   : {raw_password}\n"
        f"  Renewal    : {renewal_str}\n\n"
        f"(For security, please change your password after signing in.)\n\n"
        f"YOUR ACCOUNT MANAGER:\n"
        f"  Name       : {mgr_name}\n"
        f"  Phone      : {mgr_phone}\n"
        f"  Email      : {mgr_email}\n\n"
        f"SMSINDIAHUB SUPPORT:\n"
        f"  Phone      : {support['phone']}\n"
        f"  Email      : {support['email']}\n\n"
        f"Regards,\nSMSIndiaHub Validation Platform\n"
    )
    html_body = _render_email_template(
        badge="ACCOUNT PROVISIONED",
        accent_color="#4f46e5",
        title="Welcome to SMSIndiaHub Validation Platform",
        greeting=f"Hello {user.first_name or tenant.name},",
        intro=f"Your enterprise account for {tenant.company_name or tenant.name} is ready. Sign in using the credentials below.",
        rows=[
            ("Portal URL", support["portal_url"]),
            ("User ID (Email)", user.email),
            ("Password", raw_password),
            ("Renewal Date", renewal_str),
        ],
        extra_sections=[
            ("Assigned Account Manager", [("Name", mgr_name), ("Phone", mgr_phone), ("Email", mgr_email)]),
        ],
        cta_url=support["portal_url"],
        cta_label="Sign In to Customer Portal",
        footer_note="For your security, please update your password after your first sign-in.",
    )
    return send_platform_email(to_email=user.email, subject=subject, text_body=text_body, html_body=html_body)


def _resolve_tenant_primary_email(tenant) -> str:
    if tenant.contact_email:
        return tenant.contact_email.strip().lower()
    primary_user = (
        tenant.users.filter(is_active=True).order_by("created_at").first()
        or tenant.users.order_by("created_at").first()
    )
    return primary_user.email.strip().lower() if primary_user else ""


def send_wallet_transaction_email(
    *,
    tenant,
    tx_type: str,
    amount_paise: int,
    balance_after_paise: int,
    reference_id: str,
    description: str = "",
) -> bool:
    """Sends email confirmation whenever funds are credited or debited from a customer wallet."""
    to_email = _resolve_tenant_primary_email(tenant)
    if not to_email:
        return False

    support = get_support_details()
    amount_inr = f"₹{Decimal(amount_paise) / Decimal(100):.2f}"
    balance_inr = f"₹{Decimal(balance_after_paise) / Decimal(100):.2f}"
    is_credit = tx_type.upper() == "CREDIT"
    verb = "Credited" if is_credit else "Debited"

    subject = f"Wallet {verb}: {amount_inr} — {tenant.company_name or tenant.name}"
    text_body = (
        f"Hello {tenant.company_name or tenant.name},\n\n"
        f"Your SMSIndiaHub wallet has been {verb.lower()}.\n\n"
        f"TRANSACTION DETAILS:\n"
        f"  Type           : {tx_type.upper()}\n"
        f"  Amount         : {amount_inr}\n"
        f"  Updated Balance: {balance_inr}\n"
        f"  Reference ID   : {reference_id}\n"
        f"  Note           : {description or '-'}\n\n"
        f"Need assistance? Contact Support: {support['phone']} | {support['email']}\n"
    )
    html_body = _render_email_template(
        badge=f"WALLET {tx_type.upper()}",
        accent_color="#059669" if is_credit else "#e11d48",
        title=f"Wallet {verb}: {amount_inr}",
        greeting=f"Hello {tenant.company_name or tenant.name},",
        intro=f"An administrator wallet {verb.lower()} transaction has been posted to your SMSIndiaHub prepaid ledger.",
        rows=[
            ("Transaction Type", tx_type.upper()),
            ("Amount", f"{'+' if is_credit else '-'}{amount_inr}"),
            ("Updated Balance", balance_inr),
            ("Reference ID", reference_id),
            ("Note", description or "-"),
        ],
        cta_url=support["portal_url"],
        cta_label="View Wallet Ledger",
    )
    return send_platform_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)


def send_low_balance_alert_email(*, wallet, force: bool = False) -> bool:
    """Sends low wallet balance notification if enabled and at/below threshold (throttled 24h unless force=True)."""
    tenant = wallet.tenant
    if not wallet.low_balance_alert_enabled or not wallet.is_low_balance:
        return False

    now = timezone.now()
    if (
        not force
        and wallet.low_balance_alert_last_sent_at
        and (now - wallet.low_balance_alert_last_sent_at) < timedelta(hours=24)
    ):
        return False

    to_email = _resolve_tenant_primary_email(tenant)
    if not to_email:
        return False

    support = get_support_details()
    subject = f"Low Wallet Balance Alert (₹{wallet.balance_inr}) — Action Required"
    text_body = (
        f"Hello {tenant.company_name or tenant.name},\n\n"
        f"Your wallet balance has reached ₹{wallet.balance_inr}, which is at or below your alert threshold of "
        f"₹{wallet.low_balance_alert_threshold_inr:,}.\n\n"
        f"Please top up your wallet soon to avoid any interruption in OTP & validation services.\n\n"
        f"Support & Billing Desk: {support['phone']} | {support['email']}\n"
        f"Portal: {support['portal_url']}\n"
    )
    html_body = _render_email_template(
        badge="LOW BALANCE WARNING",
        accent_color="#d97706",
        title="Low Wallet Balance Alert — Action Required",
        greeting=f"Hello {tenant.company_name or tenant.name},",
        intro="Your SMSIndiaHub prepaid wallet balance has fallen to or below your configured alert threshold. Please top up soon to keep OTP delivery uninterrupted.",
        rows=[
            ("Current Balance", f"₹{wallet.balance_inr}"),
            ("Alert Threshold", f"₹{wallet.low_balance_alert_threshold_inr:,}"),
            ("Billing Desk", support["phone"]),
        ],
        cta_url=support["portal_url"],
        cta_label="Open Portal & Check Wallet",
    )
    sent = send_platform_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)
    if sent:
        wallet.low_balance_alert_last_sent_at = now
        wallet.save(update_fields=["low_balance_alert_last_sent_at", "updated_at"])
    return sent


def send_renewal_and_low_balance_reminder_email(
    *,
    tenant,
    wallet,
    days_remaining: int,
    milestone: Optional[str] = None,
) -> bool:
    """
    Sends renewal notifications at 15 days before expiry, 7 days before expiry,
    and on the exact expiry day (0 days remaining), plus low wallet balance status.
    Replica is sent to ADMIN_NOTIFICATION_EMAIL via send_platform_email().
    """
    to_email = _resolve_tenant_primary_email(tenant)
    if not to_email:
        return False

    support = get_support_details()
    renewal_date_str = tenant.account_renewal_date.isoformat() if tenant.account_renewal_date else "Upcoming"
    low_bal_note = (
        f"WARNING: Your current wallet balance (₹{wallet.balance_inr}) is also below your alert threshold "
        f"(₹{wallet.low_balance_alert_threshold_inr:,}).\n\n"
        if wallet and wallet.is_low_balance
        else f"Current Wallet Balance: ₹{wallet.balance_inr if wallet else '0.00'}\n\n"
    )

    if days_remaining < 0 or milestone == "EXPIRED":
        badge = "ACCOUNT EXPIRED"
        accent = "#be123c"
        subject = f"URGENT: Account & API Key Expired ({renewal_date_str}) — {tenant.company_name or tenant.name}"
        headline = "Your Account & API Key Has Expired"
        lead_text = (
            f"Your SMSIndiaHub account & API key renewal date ({renewal_date_str}) has passed. "
            "Please renew immediately to restore uninterrupted validation access."
        )
    elif days_remaining == 0 or milestone == "0D":
        badge = "EXPIRES TODAY"
        accent = "#dc2626"
        subject = f"URGENT: Account Expires Today ({renewal_date_str}) — {tenant.company_name or tenant.name}"
        headline = "Your Account & API Key Expires Today"
        lead_text = (
            f"Today ({renewal_date_str}) is the expiry / renewal date for your SMSIndiaHub account & API key."
        )
    elif days_remaining <= 7 or milestone == "7D":
        badge = "7-DAY RENEWAL REMINDER"
        accent = "#d97706"
        subject = f"Renewal & Wallet Reminder (In {days_remaining} Days) — {tenant.company_name or tenant.name}"
        headline = f"Account & API Key Renewal in {days_remaining} Day(s)"
        lead_text = (
            f"This is your 7-day advance reminder that your SMSIndiaHub account & API key renewal date is "
            f"{renewal_date_str} ({days_remaining} day(s) remaining)."
        )
    else:
        badge = "15-DAY RENEWAL NOTICE"
        accent = "#7c3aed"
        subject = f"Renewal & Wallet Notice (In {days_remaining} Days) — {tenant.company_name or tenant.name}"
        headline = f"Account & API Key Renewal in {days_remaining} Day(s)"
        lead_text = (
            f"This is your 15-day advance notice that your SMSIndiaHub account & API key renewal date is "
            f"{renewal_date_str} ({days_remaining} day(s) remaining)."
        )

    text_body = (
        f"Hello {tenant.company_name or tenant.name},\n\n"
        f"{lead_text}\n\n"
        f"{low_bal_note}"
        f"Please ensure your wallet is funded and renewal is completed on time to prevent service interruption.\n\n"
        f"Support Desk: {support['phone']} | {support['email']}\n"
        f"Portal: {support['portal_url']}\n"
    )
    html_body = _render_email_template(
        badge=badge,
        accent_color=accent,
        title=headline,
        greeting=f"Hello {tenant.company_name or tenant.name},",
        intro=lead_text,
        rows=[
            ("Company", tenant.company_name or tenant.name),
            ("Renewal / Expiry Date", renewal_date_str),
            ("Days Remaining", "Expired" if days_remaining < 0 else ("Expires Today (0 days)" if days_remaining == 0 else f"{days_remaining} day(s)")),
            ("Current Wallet Balance", f"₹{wallet.balance_inr if wallet else '0.00'}"),
        ],
        cta_url=support["portal_url"],
        cta_label="Review Account & Wallet",
    )
    return send_platform_email(to_email=to_email, subject=subject, text_body=text_body, html_body=html_body)


def send_password_reset_otp_email(*, user, otp_code: str, expires_minutes: int = 10) -> bool:
    """Sends password reset verification OTP to the registered user's email."""
    support = get_support_details()
    subject = "SMSIndiaHub Password Reset OTP"
    text_body = (
        f"Hello {user.first_name or user.email},\n\n"
        f"Your one-time verification code (OTP) to reset your SMSIndiaHub password is:\n\n"
        f"  {otp_code}\n\n"
        f"This code is valid for {expires_minutes} minutes. Do not share it with anyone.\n"
        f"If you did not request a password reset, please ignore this email or contact {support['email']}.\n"
    )
    html_body = _render_email_template(
        badge="PASSWORD RESET OTP",
        accent_color="#4f46e5",
        title="Verify Your Password Reset Request",
        greeting=f"Hello {user.first_name or user.email},",
        intro="Use the one-time verification code (OTP) below to complete your SMSIndiaHub password reset.",
        highlight_label="Your Verification Code",
        highlight_value=otp_code,
        rows=[
            ("Account Email", user.email),
            ("Valid For", f"{expires_minutes} minutes"),
        ],
        footer_note=f"Never share this OTP with anyone. If you did not request this reset, contact {support['email']}.",
    )
    return send_platform_email(to_email=user.email, subject=subject, text_body=text_body, html_body=html_body)


def send_password_changed_email(*, user) -> bool:
    """Sends security confirmation after password reset succeeds."""
    support = get_support_details()
    subject = "SMSIndiaHub Security Alert: Password Changed"
    text_body = (
        f"Hello {user.first_name or user.email},\n\n"
        f"Your SMSIndiaHub account password was just reset.\n"
        f"If you did not make this change, please contact Support immediately at {support['phone']} or {support['email']}.\n"
    )
    html_body = _render_email_template(
        badge="SECURITY ALERT",
        accent_color="#059669",
        title="Your Password Was Changed Successfully",
        greeting=f"Hello {user.first_name or user.email},",
        intro="Your SMSIndiaHub account password was updated via email OTP verification.",
        rows=[
            ("Account Email", user.email),
            ("Action", "Password Reset Completed"),
        ],
        footer_note=f"If you did not authorize this change, contact {support['phone']} or {support['email']} immediately.",
    )
    return send_platform_email(to_email=user.email, subject=subject, text_body=text_body, html_body=html_body)


def send_account_status_changed_email(*, tenant, action: str, actor_email: str = "") -> bool:
    """
    Sends an instant email to the customer (and Bcc replica to admin) when an
    administrator activates, deactivates, or suspends the account.
    """
    to_email = _resolve_tenant_primary_email(tenant)
    if not to_email:
        return False

    normalized = (action or "").strip().lower()
    company = tenant.company_name or tenant.name
    support = get_support_details()

    status_meta = {
        "activate": {
            "badge": "ACCOUNT ACTIVATED",
            "accent": "#059669",
            "status_label": "ACTIVE",
            "subject": f"Account Activated — {company}",
            "title": "Your SMSIndiaHub Account Is Now Active",
            "intro": (
                f"Your SMSIndiaHub Validation Platform account ({company}) has been activated by an administrator. "
                "API keys and dashboard access are active."
            ),
            "cta_label": "Sign In to Portal",
        },
        "deactivate": {
            "badge": "ACCOUNT DEACTIVATED",
            "accent": "#e11d48",
            "status_label": "DEACTIVATED",
            "subject": f"Account Deactivated — {company}",
            "title": "Your SMSIndiaHub Account Has Been Deactivated",
            "intro": (
                f"Your SMSIndiaHub Validation Platform account ({company}) has been deactivated by an administrator. "
                "Dashboard logins and API traffic are currently disabled."
            ),
            "cta_label": "Visit Support Portal",
        },
        "suspend": {
            "badge": "ACCESS SUSPENDED",
            "accent": "#d97706",
            "status_label": "SUSPENDED",
            "subject": f"Account Access Suspended — {company}",
            "title": "Your SMSIndiaHub Account Access Has Been Suspended",
            "intro": (
                f"Access for your SMSIndiaHub Validation Platform account ({company}) has been suspended by an administrator. "
                "Please contact our support or billing team to restore access."
            ),
            "cta_label": "Contact Support",
        },
    }
    cfg = status_meta.get(normalized)
    if not cfg:
        return False

    text_body = (
        f"Hello {company},\n\n"
        f"{cfg['intro']}\n\n"
        f"ACCOUNT STATUS DETAILS:\n"
        f"  Company       : {company}\n"
        f"  Account Email : {to_email}\n"
        f"  Status        : {cfg['status_label']}\n\n"
        f"Support Desk: {support['phone']} | {support['email']}\n"
        f"Portal: {support['portal_url']}\n"
    )
    html_body = _render_email_template(
        badge=cfg["badge"],
        accent_color=cfg["accent"],
        title=cfg["title"],
        greeting=f"Hello {company},",
        intro=cfg["intro"],
        rows=[
            ("Company", company),
            ("Account Email", to_email),
            ("Updated Status", cfg["status_label"]),
        ],
        cta_url=support["portal_url"],
        cta_label=cfg["cta_label"],
        footer_note=f"Need help? Contact Support at {support['phone']} or {support['email']}.",
    )
    return send_platform_email(to_email=to_email, subject=cfg["subject"], text_body=text_body, html_body=html_body)


def run_1week_renewal_and_low_balance_notifications(force_low_balance: bool = False) -> dict:
    """
    Scans active customer accounts for:
      1) Account/API key renewal reminders at:
         - 15 days before expiry (8..15 days window -> '15D')
         - 7 days before expiry (1..7 days window -> '7D')
         - Same day of expiry (0 days remaining -> '0D')
      2) Low wallet balance threshold alerts (24h cooldown unless force_low_balance=True)
    """
    from apps.tenants.models import Tenant, TenantType

    today = timezone.localdate()
    now = timezone.now()

    renewal_sent = 0
    renewals_15d_sent = 0
    renewals_7d_sent = 0
    renewals_0d_sent = 0
    renewals_expired_sent = 0
    low_balance_sent = 0

    customers = Tenant.objects.filter(
        tenant_type=TenantType.CUSTOMER,
        is_active=True,
        is_suspended=False,
    ).select_related("wallet")

    for tenant in customers:
        wallet = getattr(tenant, "wallet", None)
        if tenant.account_renewal_date:
            days_left = (tenant.account_renewal_date - today).days
            milestone = None
            if days_left < 0:
                milestone = "EXPIRED"
            elif days_left == 0:
                milestone = "0D"
            elif 1 <= days_left <= 7:
                milestone = "7D"
            elif 8 <= days_left <= 15:
                milestone = "15D"

            if milestone:
                milestone_key = f"{tenant.account_renewal_date.isoformat()}:{milestone}"
                sent_list = list(wallet.renewal_milestones_sent or []) if wallet else []
                if milestone_key not in sent_list:
                    if send_renewal_and_low_balance_reminder_email(
                        tenant=tenant,
                        wallet=wallet,
                        days_remaining=days_left,
                        milestone=milestone,
                    ):
                        renewal_sent += 1
                        if milestone == "EXPIRED":
                            renewals_expired_sent += 1
                        elif milestone == "15D":
                            renewals_15d_sent += 1
                        elif milestone == "7D":
                            renewals_7d_sent += 1
                        elif milestone == "0D":
                            renewals_0d_sent += 1
                        if wallet:
                            sent_list.append(milestone_key)
                            wallet.renewal_milestones_sent = sent_list
                            wallet.renewal_alert_last_sent_at = now
                            wallet.save(
                                update_fields=[
                                    "renewal_milestones_sent",
                                    "renewal_alert_last_sent_at",
                                    "updated_at",
                                ]
                            )

        # 2. Check standalone low wallet balance alert
        if wallet and send_low_balance_alert_email(wallet=wallet, force=force_low_balance):
            low_balance_sent += 1

    return {
        "renewal_reminders_sent": renewal_sent,
        "renewals_15d_sent": renewals_15d_sent,
        "renewals_7d_sent": renewals_7d_sent,
        "renewals_0d_sent": renewals_0d_sent,
        "renewals_expired_sent": renewals_expired_sent,
        "low_balance_alerts_sent": low_balance_sent,
    }

