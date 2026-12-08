import uuid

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
from apps.providers.models import TenantVoiceConfig
from apps.templates.models import DltTemplate
from apps.templates.services import resolve_otp_message_text
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
class TestVoiceTenantConfigAndDispatch(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:6]

        self.tenant = Tenant.objects.create(
            name=f"Voice Corp {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email=f"voice_{suffix}@example.com",
            password="Password123!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="Voice App",
            app_id=f"app_voice_{suffix}",
        )
        _, self.raw_key = ApiKey.generate(tenant=self.tenant, application=self.app, name="API KEY")

        OtpPolicy.objects.create(tenant=self.tenant, name="Voice Policy", is_default=True, otp_length=6)
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.VOICE,
            route="DEFAULT",
            purchase_price_paise=22,
            selling_price_paise=35,
            effective_from=timezone.now(),
        )
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=50000,
            reference_id=f"voice_init_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Initial credit",
        )

    def test_save_voice_config_and_dispatch_uses_tenant_tts_settings(self):
        self.client.credentials(HTTP_X_API_KEY=self.raw_key)

        # Reject missing {{OTP}}
        bad_res = self.client.post(
            "/api/v1/providers/voice-config/",
            {
                "caller_id": "+918047485099",
                "template_name": "voice_otp_hi",
                "voice_lang": "hi-IN",
                "voice_gender": "MALE",
                "speech_rate": "SLOW",
                "repeat_count": 2,
                "template_body": "Namaste. Verification code missing placeholder.",
            },
            format="json",
        )
        self.assertEqual(bad_res.status_code, 400)

        # Save valid Voice OTP template
        ok_res = self.client.post(
            "/api/v1/providers/voice-config/",
            {
                "caller_id": "+918047485099",
                "template_name": "voice_otp_hi",
                "category": "OTP",
                "voice_lang": "hi-IN",
                "voice_gender": "MALE",
                "speech_rate": "SLOW",
                "repeat_count": 3,
                "template_body": "Namaste! Your login verification code is {{OTP}}.",
            },
            format="json",
        )
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.data["data"]["caller_id"], "+918047485099")
        self.assertEqual(ok_res.data["data"]["voice_lang"], "hi-IN")
        self.assertEqual(ok_res.data["data"]["repeat_count"], 3)

        cfg = TenantVoiceConfig.objects.get(tenant=self.tenant)
        self.assertEqual(cfg.voice_gender, "MALE")

        tmpl = DltTemplate.objects.get(tenant=self.tenant, channel=ChannelType.VOICE)
        self.assertEqual(tmpl.sender_header, "+918047485099")
        self.assertEqual(tmpl.dlt_template_id, "voice_otp_hi")

        spoken_text = resolve_otp_message_text(self.tenant, "VOICE", "482910")
        self.assertIn("4 8 2 9 1 0", spoken_text)
        self.assertIn("I repeat", spoken_text)

        otp_req, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient="+919876543210",
            channel=ChannelType.VOICE,
        )
        attempt = otp_req.delivery_attempts.first()
        self.assertEqual(attempt.raw_response_redacted["caller_id"], "+918047485099")
        self.assertEqual(attempt.raw_response_redacted["voice_lang"], "hi-IN")
        self.assertEqual(attempt.raw_response_redacted["voice_gender"], "MALE")
        self.assertEqual(attempt.raw_response_redacted["repeat_count"], 3)

        # Verify Speech Rate SLOW vs NORMAL pause formatting
        from apps.providers.adapters.voice_provider import VoiceProviderAdapter

        self.assertEqual(
            VoiceProviderAdapter._build_voice_sentence(cfg, "482910", ""),
            "Namaste! Your login verification code is 4,,,,,8,,,,,2,,,,,9,,,,,1,,,,,0.",
        )
        cfg.speech_rate = "NORMAL"
        self.assertEqual(
            VoiceProviderAdapter._build_voice_sentence(cfg, "482910", ""),
            "Namaste! Your login verification code is 4,8,2,9,1,0.",
        )
        # When script already contains multiple {{OTP}} slots (e.g. 2x template), do not double-append repeat text
        cfg.template_body = "HI your One time password is {{OTP}}, repeating again {{OTP}}"
        cfg.repeat_count = 2
        cfg.save(update_fields=["speech_rate", "template_body", "repeat_count", "updated_at"])
        self.tenant.refresh_from_db()
        spoken_multi = resolve_otp_message_text(self.tenant, "VOICE", "123456")
        self.assertNotIn("I repeat", spoken_multi)
