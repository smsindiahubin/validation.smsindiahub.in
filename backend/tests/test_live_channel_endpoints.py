import json
import uuid
from unittest.mock import MagicMock, patch

import pytest
from django.test import TransactionTestCase
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.otp.models import OtpPolicy
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.providers.models import TenantEmailConfig, TenantVoiceConfig, TenantWhatsAppConfig
from apps.templates.models import DltTemplate
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
class TestLiveFourChannelPermanentEndpoints(TransactionTestCase):
    """
    Verifies all 4 delivery channels dispatch to their permanent shared gateway
    endpoints using each customer's own dashboard-configured credentials.
    """

    def setUp(self):
        super().setUp()
        suffix = uuid.uuid4().hex[:6]
        self.tenant = Tenant.objects.create(
            name=f"Live Channel Corp {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email=f"live_{suffix}@example.com",
            password="Password123!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="Unified App",
            app_id=f"app_live_{suffix}",
        )
        _, self.raw_key = ApiKey.generate(tenant=self.tenant, application=self.app, name="MASTER_KEY")
        OtpPolicy.objects.create(tenant=self.tenant, name="Default", is_default=True, otp_length=6)

        now = timezone.now()
        for ch, sell in (
            (ChannelType.SMS, 25),
            (ChannelType.VOICE, 35),
            (ChannelType.WHATSAPP, 25),
            (ChannelType.EMAIL, 10),
        ):
            ServicePrice.objects.create(
                tenant=None,
                channel=ch,
                route="DEFAULT",
                purchase_price_paise=sell - 5,
                selling_price_paise=sell,
                effective_from=now,
            )

        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=100000,
            reference_id=f"init_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Initial wallet balance",
        )

    def test_sms_channel_uses_permanent_send_sms_url_and_tenant_dlt_credentials(self):
        DltTemplate.objects.create(
            tenant=self.tenant,
            template_name="SMS OTP",
            sender_header="IIDMTB",
            pe_id="1001376214913784124",
            category="OTP",
            dlt_template_id="1007259412996365221",
            channel=ChannelType.SMS,
            template_body="The OTP for login is ##var##.IIDMT",
            api_key="cust_sms_api_key_test_001",
            is_active=True,
        )

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = '{"ErrorCode":"000","ErrorMessage":"Done","JobId":"sih_sms_9911"}'
        mock_resp.json.return_value = {"ErrorCode": "000", "ErrorMessage": "Done", "JobId": "sih_sms_9911"}

        with patch("apps.providers.adapters.smsindiahub_live.requests.post", return_value=mock_resp) as mock_post:
            otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient="+919109922292",
                channel=ChannelType.SMS,
            )

        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args[0][0], "https://cloud.smsindiahub.in/api/mt/SendSMS")
        data = mock_post.call_args[1]["data"]
        self.assertEqual(data["APIKey"], "cust_sms_api_key_test_001")
        self.assertEqual(data["senderid"], "IIDMTB")
        self.assertEqual(data["channel"], "Trans")
        self.assertEqual(data["DCS"], "0")
        self.assertEqual(data["flashsms"], "0")
        self.assertEqual(data["number"], "919109922292")
        self.assertEqual(data["text"], f"The OTP for login is {raw_otp}.IIDMT")
        self.assertEqual(data["DLTTemplateId"], "1007259412996365221")
        self.assertEqual(data["route"], "0")
        self.assertEqual(data["PEId"], "1001376214913784124")
        self.assertEqual(otp_req.delivery_attempts.first().provider_reference_id, "sih_sms_9911")

    def test_voice_channel_uses_permanent_broadcasting_url_and_tenant_voice_credentials(self):
        TenantVoiceConfig.objects.create(
            tenant=self.tenant,
            voice_user_id="cust_voice_usr",
            api_key="cust_voice_token_999",
            plan_id="6",
            caller_id="+918047485001",
            template_name="voice_otp_en",
            voice_lang="en-IN",
            voice_gender="FEMALE",
            speech_rate="SLOW",
            repeat_count=2,
            template_body="HI your One time password is {{OTP}}",
            is_active=True,
        )

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = '{"status":"success","broadcastId":"vb_123456"}'
        mock_resp.json.return_value = {"status": "success", "broadcastId": "vb_123456"}

        with patch("apps.providers.adapters.voice_provider.requests.get", return_value=mock_resp) as mock_get:
            otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient="+919109222291",
                channel=ChannelType.VOICE,
            )

        mock_get.assert_called_once()
        self.assertEqual(mock_get.call_args[0][0], "https://voice.smsindiahub.in/vb-api/v2/broadcasting")
        params = mock_get.call_args[1]["params"]
        self.assertEqual(params["userId"], "cust_voice_usr")
        self.assertEqual(params["userToken"], "cust_voice_token_999")
        self.assertEqual(params["apiType"], "tts")
        self.assertEqual(params["ttsType"], "normal")
        self.assertEqual(params["language"], "EN")
        self.assertEqual(params["voiceGender"], "F")
        self.assertEqual(params["countryCodeName"], "IN")
        self.assertEqual(params["includesCountryCode"], "N")
        self.assertEqual(params["contacts"], json.dumps([{"mobile": "9109222291"}]))
        self.assertEqual(params["route"], "transactional")
        self.assertEqual(params["planId"], "6")
        self.assertEqual(params["planType"], "A")
        self.assertEqual(params["sentence"], f"HI your One time password is {util_join_digits(raw_otp)}")
        self.assertEqual(otp_req.delivery_attempts.first().provider_reference_id, "vb_123456")

    def test_whatsapp_channel_uses_permanent_omni_smsindiahub_url(self):
        TenantWhatsAppConfig.objects.create(
            tenant=self.tenant,
            api_key="cust_wa_bearer_key_777",
            phone_number_id="366495169886301",
            waba_id="2282574668978919",
            template_name="smsindiahub_otp",
            template_lang="en",
            button_type="COPY_CODE",
            template_body="Use {{OTP}} to log in.",
        )

        mock_resp = MagicMock()
        mock_resp.read.return_value = json.dumps({"messages": [{"id": "wamid.omni_test_777"}]}).encode("utf-8")
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_resp
        mock_cm.__exit__.return_value = False

        with patch("urllib.request.urlopen", return_value=mock_cm) as mock_urlopen:
            otp_req, _, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient="+919876543210",
                channel=ChannelType.WHATSAPP,
            )

        sent_req = mock_urlopen.call_args[0][0]
        self.assertEqual(sent_req.full_url, "https://omni.smsindiahub.in/v23.0/366495169886301/messages")
        self.assertEqual(sent_req.get_header("Authorization"), "Bearer cust_wa_bearer_key_777")
        self.assertEqual(otp_req.delivery_attempts.first().provider_reference_id, "wamid.omni_test_777")

    def test_email_channel_uses_permanent_sendgrid_url_with_template_id_and_otp_data(self):
        TenantEmailConfig.objects.create(
            tenant=self.tenant,
            api_key="SG.cust_live_key_abc123",
            from_email="auth@customer.example.com",
            from_name="Customer Auth",
            template_name="Customer OTP Template",
            template_id="d-231f609c79ea48669aff7d4f278d301c",
            is_active=True,
        )

        mock_resp = MagicMock()
        mock_resp.status = 202
        mock_resp.headers = {"X-Message-Id": "sg_msg_live_456"}
        mock_cm = MagicMock()
        mock_cm.__enter__.return_value = mock_resp
        mock_cm.__exit__.return_value = False

        with patch("urllib.request.urlopen", return_value=mock_cm) as mock_urlopen:
            otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient="enduser@example.com",
                channel=ChannelType.EMAIL,
            )

        sent_req = mock_urlopen.call_args[0][0]
        self.assertEqual(sent_req.full_url, "https://api.sendgrid.com/v3/mail/send")
        self.assertEqual(sent_req.get_header("Authorization"), "Bearer SG.cust_live_key_abc123")
        payload = json.loads(sent_req.data.decode("utf-8"))
        self.assertEqual(payload["template_id"], "d-231f609c79ea48669aff7d4f278d301c")
        self.assertEqual(payload["personalizations"][0]["dynamic_template_data"]["otp"], raw_otp)
        self.assertEqual(otp_req.delivery_attempts.first().provider_reference_id, "sg_msg_live_456")


def util_join_digits(otp: str) -> str:
    return ",,,,,".join(list(otp))
