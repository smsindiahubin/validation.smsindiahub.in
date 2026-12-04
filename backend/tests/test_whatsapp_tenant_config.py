import json
import uuid
from unittest.mock import MagicMock, patch

import pytest
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.otp.models import OtpPolicy
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.providers.models import TenantWhatsAppConfig
from apps.templates.models import DltTemplate
from apps.templates.services import TemplateService, extract_template_placeholders, resolve_otp_message_text
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
class TestWhatsAppTenantConfigAndDispatch(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:6]

        self.tenant_a = Tenant.objects.create(
            name=f"Tenant Alpha {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user_a = User.objects.create_user(
            email=f"alpha_{suffix}@example.com",
            password="Password123!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        self.app_a = Application.objects.create(tenant=self.tenant_a, name="App Alpha", app_id=f"app_alpha_{suffix}")
        _, self.raw_key_a = ApiKey.generate(tenant=self.tenant_a, application=self.app_a, name="API KEY")

        self.tenant_b = Tenant.objects.create(
            name=f"Tenant Beta {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.app_b = Application.objects.create(tenant=self.tenant_b, name="App Beta", app_id=f"app_beta_{suffix}")
        _, self.raw_key_b = ApiKey.generate(tenant=self.tenant_b, application=self.app_b, name="API KEY")

        OtpPolicy.objects.create(tenant=self.tenant_a, name="Default A", is_default=True, otp_length=6)
        OtpPolicy.objects.create(tenant=self.tenant_b, name="Default B", is_default=True, otp_length=6)

        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.WHATSAPP,
            route="DEFAULT",
            purchase_price_paise=16,
            selling_price_paise=25,
            effective_from=timezone.now(),
        )

        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=50000,
            reference_id=f"init_a_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Initial credit A",
        )
        WalletService.credit_wallet(
            tenant=self.tenant_b,
            amount_paise=50000,
            reference_id=f"init_b_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Initial credit B",
        )

    def test_save_whatsapp_config_via_any_api_key_and_enforce_otp_var(self):
        # Unconfigured GET returns is_configured=False
        self.client.credentials(HTTP_X_API_KEY=self.raw_key_a)
        res_get = self.client.get("/api/v1/providers/whatsapp-config/")
        self.assertEqual(res_get.status_code, 200)
        self.assertFalse(res_get.data["data"]["is_configured"])

        # Missing {{OTP}} is rejected cleanly
        bad_payload = {
            "api_key": "bd1017f7-8e74-4fe9-ac2c-d3f9de82fd3c",
            "phone_number_id": "366495169886301",
            "waba_id": "2282574668978919",
            "template_name": "smsindiahub_otp",
            "template_lang": "en",
            "category": "AUTHENTICATION",
            "button_type": "COPY_CODE",
            "template_body": "Your verification code is missing placeholder.",
        }
        res_bad = self.client.post("/api/v1/providers/whatsapp-config/", bad_payload, format="json")
        self.assertEqual(res_bad.status_code, 400)

        # Valid save with {{OTP}} at the start/middle/end succeeds and persists in DB
        good_payload = {
            **bad_payload,
            "template_body": "{{OTP}} is your verification code for Alpha App. Valid for 5 minutes.",
        }
        res_ok = self.client.post("/api/v1/providers/whatsapp-config/", good_payload, format="json")
        self.assertEqual(res_ok.status_code, 200)
        self.assertTrue(res_ok.data["data"]["is_configured"])
        self.assertEqual(res_ok.data["data"]["masked_key"], "bd1017...fd3c")
        self.assertNotIn("bd1017f7-8e74-4fe9-ac2c-d3f9de82fd3c", json.dumps(res_ok.data))

        cfg = TenantWhatsAppConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(cfg.api_key, "bd1017f7-8e74-4fe9-ac2c-d3f9de82fd3c")
        self.assertEqual(cfg.phone_number_id, "366495169886301")
        self.assertEqual(cfg.template_name, "smsindiahub_otp")

        # Synced DltTemplate exists in DB and renders {{OTP}} without leftover braces
        tmpl = DltTemplate.objects.get(tenant=self.tenant_a, channel=ChannelType.WHATSAPP)
        self.assertEqual(tmpl.dlt_template_id, "smsindiahub_otp")
        self.assertEqual(extract_template_placeholders(tmpl.template_body), ["{{OTP}}"])
        rendered = TemplateService.render_template(tmpl, ["482910"])
        self.assertEqual(
            rendered["rendered_text"],
            "482910 is your verification code for Alpha App. Valid for 5 minutes.",
        )

        # Updating only template_body preserves previously saved Omni api_key
        res_update = self.client.post(
            "/api/v1/providers/whatsapp-config/",
            {
                "phone_number_id": "366495169886301",
                "template_name": "smsindiahub_otp",
                "template_body": "Welcome! Your login OTP is {{OTP}}.",
            },
            format="json",
        )
        self.assertEqual(res_update.status_code, 200)
        cfg.refresh_from_db()
        self.assertEqual(cfg.api_key, "bd1017f7-8e74-4fe9-ac2c-d3f9de82fd3c")
        self.assertEqual(resolve_otp_message_text(self.tenant_a, "WHATSAPP", "991122"), "Welcome! Your login OTP is 991122.")

        # Strict tenant isolation: Tenant B remains unconfigured
        self.client.credentials(HTTP_X_API_KEY=self.raw_key_b)
        res_b = self.client.get("/api/v1/providers/whatsapp-config/")
        self.assertEqual(res_b.status_code, 200)
        self.assertFalse(res_b.data["data"]["is_configured"])

    def test_live_omni_dispatch_uses_tenant_own_omni_credentials(self):
        TenantWhatsAppConfig.objects.create(
            tenant=self.tenant_a,
            api_key="omni-secret-tenant-a-9999",
            phone_number_id="366495169886301",
            waba_id="2282574668978919",
            template_name="alpha_auth_otp",
            template_lang="en",
            button_type="COPY_CODE",
            template_body="Use {{OTP}} to log in to Alpha.",
            api_base_url="https://omni.smsindiahub.in/v23.0",
        )

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"messages": [{"id": "wamid.live_alpha_123"}]}).encode("utf-8")
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_resp
        mock_cm.__exit__.return_value = False

        with patch("urllib.request.urlopen", return_value=mock_cm) as mock_urlopen:
            otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant_a,
                application=self.app_a,
                recipient="+919876543210",
                channel=ChannelType.WHATSAPP,
            )

        self.assertEqual(mock_urlopen.call_count, 1)
        sent_req = mock_urlopen.call_args[0][0]
        self.assertEqual(sent_req.full_url, "https://omni.smsindiahub.in/v23.0/366495169886301/messages")
        self.assertEqual(sent_req.get_header("Authorization"), "Bearer omni-secret-tenant-a-9999")
        body = json.loads(sent_req.data.decode("utf-8"))
        self.assertEqual(body["to"], "919876543210")
        self.assertEqual(body["template"]["name"], "alpha_auth_otp")
        self.assertEqual(body["template"]["components"][0]["parameters"][0]["text"], raw_otp)
        self.assertEqual(otp_req.delivery_attempts.first().provider_reference_id, "wamid.live_alpha_123")
