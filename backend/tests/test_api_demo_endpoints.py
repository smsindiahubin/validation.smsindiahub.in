import uuid
from unittest.mock import patch

import pytest
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import ApiDemoConfiguration, User, UserRole
from apps.api_keys.models import ApiKey, ApiKeyScope
from apps.applications.models import Application
from apps.otp.models import OtpRequest, OtpStatus
from apps.pricing.models import ChannelType, ServicePrice
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
class TestAdminApiVerificationDemo(TransactionTestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:6]

        self.admin = User.objects.create_superuser(
            email=f"admin_demo_{suffix}@smsindiahub.in",
            password="AdminPassword2026!",
            first_name="Root",
            last_name="Admin",
            is_root_admin=True,
        )

        self.tenant = Tenant.objects.create(
            name=f"Demo Company {suffix}",
            company_name=f"Demo Corp {suffix}",
            contact_email=f"abhishek_{suffix}@gmail.com",
            tenant_type=TenantType.CUSTOMER,
        )
        self.customer = User.objects.create_user(
            email=f"abhishek_{suffix}@gmail.com",
            password="CustomerPassword2026!",
            first_name="Abhishek",
            last_name="Tester",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="Demo App",
            app_id=f"app_demo_{suffix}",
        )
        self.api_key, self.raw_key = ApiKey.generate(
            tenant=self.tenant,
            application=self.app,
            name="Demo Universal Key",
            scopes=[ApiKeyScope.OTP_SEND, ApiKeyScope.OTP_VERIFY, ApiKeyScope.REPORTS_READ],
        )

        for ch, price in [
            (ChannelType.SMS, 20),
            (ChannelType.WHATSAPP, 25),
            (ChannelType.VOICE, 35),
            (ChannelType.EMAIL, 5),
        ]:
            ServicePrice.objects.create(
                tenant=None,
                channel=ch,
                route="DEFAULT",
                purchase_price_paise=1,
                selling_price_paise=price,
                effective_from=timezone.now(),
            )

        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=1000,
            reference_id=f"demo_init_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Demo initial balance",
        )

    def test_demo_endpoints_strictly_admin_only(self):
        # Unauthenticated rejected
        r_anon = self.client.get("/api/v1/admin/customers/demo-config/")
        self.assertEqual(r_anon.status_code, 403)

        # Customer user rejected even when trying to save or send
        self.client.force_authenticate(user=self.customer)
        r_cust_get = self.client.get("/api/v1/admin/customers/demo-config/")
        self.assertEqual(r_cust_get.status_code, 403)

        r_cust_post = self.client.post(
            "/api/v1/admin/customers/demo-config/",
            {"api_key": self.raw_key},
            format="json",
        )
        self.assertEqual(r_cust_post.status_code, 403)

        r_cust_send = self.client.post(
            "/api/v1/admin/customers/demo-otp/send/",
            {"channel": "SMS", "recipient": "+919876543210"},
            format="json",
        )
        self.assertEqual(r_cust_send.status_code, 403)

    def test_admin_save_key_and_send_verify_all_four_channels(self):
        self.client.force_authenticate(user=self.admin)

        # Invalid API key rejected
        r_bad = self.client.post(
            "/api/v1/admin/customers/demo-config/",
            {"api_key": "val_live_invalid_secret"},
            format="json",
        )
        self.assertEqual(r_bad.status_code, 400)

        # Valid API key accepted, raw secret never echoed back
        r_save = self.client.post(
            "/api/v1/admin/customers/demo-config/",
            {"api_key": self.raw_key},
            format="json",
        )
        self.assertEqual(r_save.status_code, 200)
        profile = r_save.data["data"]
        self.assertTrue(profile["configured"])
        self.assertTrue(profile["key_valid"])
        self.assertEqual(profile["user_name"], "Abhishek Tester")
        self.assertEqual(profile["email"], self.customer.email)
        self.assertEqual(profile["company_name"], self.tenant.company_name)
        self.assertEqual(profile["wallet_balance_inr"], "10.00")
        self.assertNotIn(self.raw_key, str(r_save.data))
        self.assertEqual(ApiDemoConfiguration.objects.count(), 1)

        # Send + Verify across all 4 channels (SMS, WHATSAPP, VOICE, EMAIL)
        channel_cases = [
            ("SMS", "+919876543211", 20),
            ("WHATSAPP", "+919876543212", 25),
            ("VOICE", "+919876543213", 35),
            ("EMAIL", "demo.recipient@example.com", 5),
        ]
        expected_bal = 1000
        sent_ids = {}

        for idx, (ch, recipient, fee) in enumerate(channel_cases, start=1):
            test_code = f"65432{idx}"
            with patch("apps.otp.services.OtpService.generate_raw_code", return_value=test_code):
                r_send = self.client.post(
                    "/api/v1/admin/customers/demo-otp/send/",
                    {"channel": ch, "recipient": recipient},
                    format="json",
                )
            self.assertEqual(r_send.status_code, 201, msg=f"{ch} send failed: {r_send.data}")
            send_data = r_send.data["data"]
            self.assertEqual(send_data["channel"], ch)
            self.assertEqual(send_data["status"], OtpStatus.ACTIVE)
            expected_bal -= fee
            self.assertEqual(send_data["account"]["wallet_balance_paise"], expected_bal)
            sent_ids[ch] = send_data["request_id"]

            otp_obj = OtpRequest.objects.get(id=send_data["request_id"])

            # Channel mismatch guard: wrong channel must reject cleanly
            wrong_ch = "EMAIL" if ch != "EMAIL" else "SMS"
            r_mismatch = self.client.post(
                "/api/v1/admin/customers/demo-otp/verify/",
                {"channel": wrong_ch, "request_id": send_data["request_id"], "code": test_code},
                format="json",
            )
            self.assertEqual(r_mismatch.status_code, 400)

            r_verify = self.client.post(
                "/api/v1/admin/customers/demo-otp/verify/",
                {"channel": ch, "request_id": send_data["request_id"], "code": test_code},
                format="json",
            )
            self.assertEqual(r_verify.status_code, 200)
            self.assertTrue(r_verify.data["data"]["verified"])
            otp_obj.refresh_from_db()
            self.assertEqual(otp_obj.status, OtpStatus.VERIFIED)

        # Revoking the linked API key blocks further sends safely
        self.api_key.is_active = False
        self.api_key.save(update_fields=["is_active", "updated_at"])
        r_revoked = self.client.post(
            "/api/v1/admin/customers/demo-otp/send/",
            {"channel": "SMS", "recipient": "+919876543219"},
            format="json",
        )
        self.assertEqual(r_revoked.status_code, 400)
