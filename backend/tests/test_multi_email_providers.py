import json
import uuid
from unittest.mock import MagicMock, patch

import pytest
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.applications.models import Application
from apps.otp.services import OtpService
from apps.pricing.models import BillingUnit, ChannelType, ServicePrice
from apps.providers.adapters.email_provider import EmailProviderAdapter
from apps.providers.models import EmailProviderType, TenantEmailConfig
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


def _make_mock_http_response(status_code=200, body=None, headers=None):
    resp = MagicMock()
    resp.status = status_code
    resp.headers = headers or {}
    payload = json.dumps(body if body is not None else {"message": "OK"}).encode("utf-8")
    resp.read.return_value = payload
    resp.__enter__ = lambda s: s
    resp.__exit__ = lambda s, exc_type, exc, tb: False
    return resp


@pytest.mark.django_db(transaction=True)
class TestMultiEmailProviders(TransactionTestCase):
    """Tests configuration, SSRF/header validation, credential retention, and dispatch for all 7 Email providers."""

    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:8]
        self.tenant = Tenant.objects.create(
            name=f"MultiMail {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="MultiMail App",
            app_id=f"app_mm_{suffix}",
            is_active=True,
        )
        WalletService.get_or_create_wallet(self.tenant)
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=50000,
            reference_id=f"test_topup_{suffix}",
            description="Test MultiMail credit",
        )
        ServicePrice.objects.update_or_create(
            tenant=None,
            channel=ChannelType.EMAIL,
            route="DEFAULT",
            defaults={
                "purchase_price_paise": 3,
                "selling_price_paise": 5,
                "currency": "INR",
                "unit": BillingUnit.PER_SUBMISSION,
            },
        )
        self.user = User.objects.create_user(
            email=f"owner_{suffix}@multimail.in",
            password="StrongPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )
        self.client.force_authenticate(user=self.user)

    def test_provider_credential_retention_when_switching_and_no_secret_leak(self):
        # 1. Save SendGrid config
        res_sg = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "SENDGRID",
                "api_key": "SG.sendgrid_secret_key_alpha_12345",
                "from_email": "auth@brand.in",
                "from_name": "Brand Auth",
                "template_id": "d-11112222333344445555666677778888",
            },
            format="json",
        )
        self.assertEqual(res_sg.status_code, 200)
        self.assertEqual(res_sg.data["data"]["provider_name"], "SENDGRID")
        self.assertTrue(res_sg.data["data"]["saved_providers"]["SENDGRID"]["configured"])

        # 2. Save Brevo config without wiping SendGrid secret
        res_brevo = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "BREVO",
                "api_key": "xkeysib-brevo-secret-9988776655",
                "from_email": "otp@brand.in",
                "from_name": "Brand Brevo",
                "template_id": "42",
                "subject": "Verify your OTP",
            },
            format="json",
        )
        self.assertEqual(res_brevo.status_code, 200)
        self.assertEqual(res_brevo.data["data"]["provider_name"], "BREVO")
        saved = res_brevo.data["data"]["saved_providers"]
        self.assertTrue(saved["SENDGRID"]["configured"])
        self.assertTrue(saved["BREVO"]["configured"])
        self.assertNotIn("SG.sendgrid_secret_key_alpha_12345", json.dumps(res_brevo.data))
        self.assertNotIn("xkeysib-brevo-secret-9988776655", json.dumps(res_brevo.data))

        # 3. Switch back to SENDGRID with blank api_key -> retains SendGrid secret
        res_switch = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "SENDGRID",
                "from_email": "auth@brand.in",
                "template_id": "d-11112222333344445555666677778888",
            },
            format="json",
        )
        self.assertEqual(res_switch.status_code, 200)
        cfg = TenantEmailConfig.objects.get(tenant=self.tenant)
        self.assertEqual(cfg.provider_name, EmailProviderType.SENDGRID)
        self.assertEqual(cfg.get_provider_secret("SENDGRID"), "SG.sendgrid_secret_key_alpha_12345")
        self.assertEqual(cfg.get_provider_secret("BREVO"), "xkeysib-brevo-secret-9988776655")

    def test_provider_validation_rules_and_ssrf_blocking(self):
        # Brevo rejects non-numeric template ID
        res_brevo_bad = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "BREVO",
                "api_key": "xkeysib-1234567890",
                "from_email": "otp@brand.in",
                "template_id": "non-numeric-id",
            },
            format="json",
        )
        self.assertEqual(res_brevo_bad.status_code, 400)

        # Custom SMTP blocks loopback / metadata SSRF targets
        for bad_host in ("127.0.0.1", "localhost", "169.254.169.254", "10.0.0.5"):
            res_ssrf = self.client.post(
                "/api/v1/providers/email-config/",
                {
                    "provider_name": "CUSTOM_SMTP",
                    "api_key": "smtp_pass_123",
                    "from_email": "otp@brand.in",
                    "smtp_host": bad_host,
                    "smtp_port": 587,
                    "smtp_username": "smtpuser",
                },
                format="json",
            )
            self.assertEqual(res_ssrf.status_code, 400, f"Expected SSRF rejection for {bad_host}")

        # Gmail strips spaces from 16-char Google App Password & locks host to smtp.gmail.com
        res_gmail = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "GMAIL",
                "api_key": "abcd efgh ijkl mnop",
                "from_email": "mybrand@gmail.com",
                "from_name": "MyBrand OTP",
            },
            format="json",
        )
        self.assertEqual(res_gmail.status_code, 200)
        cfg = TenantEmailConfig.objects.get(tenant=self.tenant)
        self.assertEqual(cfg.provider_name, EmailProviderType.GMAIL)
        self.assertEqual(cfg.smtp_host, "smtp.gmail.com")
        self.assertEqual(cfg.smtp_port, 587)
        self.assertEqual(cfg.smtp_username, "mybrand@gmail.com")
        self.assertEqual(cfg.get_provider_secret("GMAIL"), "abcdefghijklmnop")

    @patch("urllib.request.urlopen")
    def test_rest_providers_dispatch_expected_payloads(self, mock_urlopen):
        # 1. ZeptoMail (.com + template endpoint)
        mock_urlopen.return_value = _make_mock_http_response(
            200,
            {"request_id": "zepto-req-1", "message": "OK"},
        )
        cfg = TenantEmailConfig.objects.create(
            tenant=self.tenant,
            provider_name=EmailProviderType.ZEPTOMAIL,
            from_email="otp@brand.in",
            from_name="Brand OTP",
            provider_region="com",
            template_id="2d6f.abc123",
            reply_to_email="support@brand.in",
        )
        cfg.set_provider_secret("ZEPTOMAIL", "Zoho-enczapikey token_xyz_123")
        cfg.save()

        res_z = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="Your OTP code is 482910.",
            correlation_id="corr-zepto-1",
            metadata={"otp_code": "482910"},
        )
        self.assertEqual(res_z.outcome.value, "ACCEPTED")
        self.assertEqual(res_z.raw_response_redacted["gateway"], "ZEPTOMAIL_LIVE_API")
        req_z = mock_urlopen.call_args[0][0]
        self.assertEqual(req_z.full_url, "https://api.zeptomail.com/v1.1/email/template")
        self.assertEqual(req_z.headers["Authorization"], "Zoho-enczapikey token_xyz_123")
        payload_z = json.loads(req_z.data.decode("utf-8"))
        self.assertEqual(payload_z["template_key"], "2d6f.abc123")
        self.assertEqual(payload_z["merge_info"]["OTP"], "482910")

        # 2. Brevo (numeric templateId)
        mock_urlopen.return_value = _make_mock_http_response(201, {"messageId": "<brevo-1@brand.in>"})
        cfg.provider_name = EmailProviderType.BREVO
        cfg.template_id = "12"
        cfg.set_provider_secret("BREVO", "xkeysib-live-test-key")
        cfg.save()

        res_b = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="Your code is 771122.",
            correlation_id="corr-brevo-1",
            metadata={"otp_code": "771122"},
        )
        self.assertEqual(res_b.outcome.value, "ACCEPTED")
        req_b = mock_urlopen.call_args[0][0]
        self.assertEqual(req_b.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(req_b.headers["Api-key"], "xkeysib-live-test-key")
        payload_b = json.loads(req_b.data.decode("utf-8"))
        self.assertEqual(payload_b["templateId"], 12)
        self.assertEqual(payload_b["params"]["OTP"], "771122")

        # 3. Resend (direct HTML + subject)
        mock_urlopen.return_value = _make_mock_http_response(200, {"id": "re_msg_9911"})
        cfg.provider_name = EmailProviderType.RESEND
        cfg.template_id = ""
        cfg.subject = "Login OTP Code"
        cfg.set_provider_secret("RESEND", "re_live_12345")
        cfg.save()

        res_r = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="Code is 556677.",
            correlation_id="corr-resend-1",
            metadata={"otp_code": "556677"},
        )
        self.assertEqual(res_r.outcome.value, "ACCEPTED")
        req_r = mock_urlopen.call_args[0][0]
        self.assertEqual(req_r.full_url, "https://api.resend.com/emails")
        payload_r = json.loads(req_r.data.decode("utf-8"))
        self.assertEqual(payload_r["subject"], "Login OTP Code")
        self.assertIn("556677", payload_r["html"])

        # 4. Mandrill (send-template.json when slug set)
        mock_urlopen.return_value = _make_mock_http_response(
            200,
            [{"email": "user@example.com", "status": "sent", "_id": "mandrill-id-1"}],
        )
        cfg.provider_name = EmailProviderType.MANDRILL
        cfg.template_id = "otp-login-slug"
        cfg.set_provider_secret("MANDRILL", "md-key-123456")
        cfg.save()

        res_m = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="Code is 909090.",
            correlation_id="corr-mandrill-1",
            metadata={"otp_code": "909090"},
        )
        self.assertEqual(res_m.outcome.value, "ACCEPTED")
        self.assertEqual(res_m.provider_reference_id, "mandrill-id-1")
        req_m = mock_urlopen.call_args[0][0]
        self.assertEqual(req_m.full_url, "https://mandrillapp.com/api/1.0/messages/send-template.json")
        payload_m = json.loads(req_m.data.decode("utf-8"))
        self.assertEqual(payload_m["template_name"], "otp-login-slug")

    @patch("apps.providers.adapters.email_provider.EmailMultiAlternatives.send", return_value=1)
    @patch("apps.providers.adapters.email_provider.get_connection")
    def test_gmail_and_custom_smtp_dispatch(self, mock_get_conn, mock_send):
        mock_conn = MagicMock()
        mock_get_conn.return_value = mock_conn

        cfg = TenantEmailConfig.objects.create(
            tenant=self.tenant,
            provider_name=EmailProviderType.GMAIL,
            from_email="alerts@gmail.com",
            from_name="Alerts OTP",
            smtp_host="smtp.gmail.com",
            smtp_port=587,
            smtp_username="alerts@gmail.com",
            smtp_use_tls=True,
        )
        cfg.set_provider_secret("GMAIL", "abcdefghijklmnop")
        cfg.save()

        res_g = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="Gmail OTP is 334455.",
            correlation_id="corr-gmail-1",
            metadata={"otp_code": "334455"},
        )
        self.assertEqual(res_g.outcome.value, "ACCEPTED")
        self.assertEqual(res_g.raw_response_redacted["gateway"], "GMAIL_LIVE_SMTP")
        mock_get_conn.assert_called_with(
            backend="django.core.mail.backends.smtp.EmailBackend",
            host="smtp.gmail.com",
            port=587,
            username="alerts@gmail.com",
            password="abcdefghijklmnop",
            use_tls=True,
            use_ssl=False,
            timeout=10,
            fail_silently=False,
        )
        mock_send.assert_called_once()

        # Custom Amazon SES SMTP over port 465 SSL
        mock_send.reset_mock()
        cfg.provider_name = EmailProviderType.CUSTOM_SMTP
        cfg.smtp_host = "email-smtp.ap-south-1.amazonaws.com"
        cfg.smtp_port = 465
        cfg.smtp_username = "AKIA_TEST_USER"
        cfg.smtp_use_tls = False
        cfg.set_provider_secret("CUSTOM_SMTP", "ses_smtp_secret")
        cfg.save()

        res_ses = EmailProviderAdapter(tenant=self.tenant).submit_message(
            recipient="user@example.com",
            message_text="SES OTP is 667788.",
            correlation_id="corr-ses-1",
            metadata={"otp_code": "667788"},
        )
        self.assertEqual(res_ses.outcome.value, "ACCEPTED")
        self.assertEqual(res_ses.raw_response_redacted["gateway"], "CUSTOM_SMTP_LIVE_SMTP")
        mock_get_conn.assert_called_with(
            backend="django.core.mail.backends.smtp.EmailBackend",
            host="email-smtp.ap-south-1.amazonaws.com",
            port=465,
            username="AKIA_TEST_USER",
            password="ses_smtp_secret",
            use_tls=False,
            use_ssl=True,
            timeout=10,
            fail_silently=False,
        )

    @patch("urllib.request.urlopen")
    def test_dashboard_email_dispatch_and_otp_service_e2e(self, mock_urlopen):
        mock_urlopen.return_value = _make_mock_http_response(200, {"id": "re_e2e_1"})
        res_save = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "provider_name": "RESEND",
                "api_key": "re_live_e2e_key",
                "from_email": "verify@brand.in",
                "from_name": "Brand Security",
                "subject": "Security OTP",
            },
            format="json",
        )
        self.assertEqual(res_save.status_code, 200)

        # Dashboard live dispatcher endpoint
        res_disp = self.client.post(
            "/api/v1/providers/email-dispatch/",
            {
                "provider_name": "RESEND",
                "recipients": "one@example.com, two@example.com",
                "body_format": "Your code is ##var##.",
            },
            format="json",
        )
        self.assertEqual(res_disp.status_code, 200)
        self.assertEqual(res_disp.data["data"]["provider_name"], "RESEND")
        self.assertEqual(len(res_disp.data["data"]["results"]), 2)
        self.assertEqual(res_disp.data["data"]["results"][0]["status"], "ACCEPTED")

        # OtpService live EMAIL OTP generation + dispatch
        otp_req, raw_otp, is_dup = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient="final@example.com",
            channel="EMAIL",
        )
        self.assertFalse(is_dup)
        self.assertTrue(raw_otp)
        self.assertEqual(otp_req.status, "ACTIVE")
        self.assertEqual(otp_req.channel, "EMAIL")
