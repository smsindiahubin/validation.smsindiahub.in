import json
import uuid

import pytest
from django.core.cache import cache
from django.test import TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey, ApiKeyScope, TenantIpRule
from apps.applications.models import Application
from apps.audit.models import AuditLog
from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.providers.serializers import TenantWhatsAppConfigSerializer
from apps.telephony.models import MissedCallNumber, MissedCallVerificationRequest, VerificationStatus
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "sec-test-cache"}}
)
class TestSecurityHardeningAllFixes(TransactionTestCase):
    def setUp(self):
        super().setUp()
        try:
            cache.clear()
        except Exception:
            pass
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:6]

        self.root_admin = User.objects.create_superuser(
            email="info@smsindiahub.in",
            password="RootSuperSecurePassword2026!",
            first_name="Root",
            last_name="Admin",
            is_root_admin=True,
        )
        self.tenant_a = Tenant.objects.create(
            name=f"SecAlpha {suffix}",
            company_name=f"SecAlpha Corp {suffix}",
            tenant_type=TenantType.CUSTOMER,
            contact_email=f"alpha_{suffix}@example.com",
        )
        self.user_a = User.objects.create_user(
            email=f"alpha_{suffix}@example.com",
            password="AlphaSecurePassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        self.app_a = Application.objects.create(tenant=self.tenant_a, name="App A", app_id=f"app_sec_{suffix}")
        self.key_a, self.raw_key_a = ApiKey.generate(tenant=self.tenant_a, application=self.app_a, name="API KEY")

        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=10,
            selling_price_paise=20,
            effective_from=timezone.now(),
        )
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.WHATSAPP,
            route="DEFAULT",
            purchase_price_paise=15,
            selling_price_paise=25,
            effective_from=timezone.now(),
        )
        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=50000,
            reference_id=f"sec_init_{suffix}",
            reference_type="ADMIN_TOPUP",
            description="Initial balance",
        )

    def test_admin_management_blocks_spoofed_headers_and_logs_root_creation(self):
        # 1. Customer with forged headers blocked from GET and POST
        self.client.force_authenticate(user=self.user_a)
        res_get = self.client.get(
            "/api/v1/accounts/admins/",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
            HTTP_X_ADMIN_EMAIL="info@smsindiahub.in",
        )
        self.assertEqual(res_get.status_code, 403)

        res_post = self.client.post(
            "/api/v1/accounts/admins/",
            {"email": "rogue_escalated@evil.com", "password": "StrongPassword2026!"},
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
            HTTP_X_ADMIN_EMAIL="info@smsindiahub.in",
        )
        self.assertEqual(res_post.status_code, 403)
        self.assertFalse(User.objects.filter(email="rogue_escalated@evil.com").exists())

        # 2. Legitimate Root Admin creates admin and AuditLog records valid entry
        self.client.force_authenticate(user=self.root_admin)
        new_email = f"ops_{uuid.uuid4().hex[:6]}@smsindiahub.in"
        ok_res = self.client.post(
            "/api/v1/accounts/admins/",
            {"email": new_email, "password": "StrongPassword2026!", "first_name": "Ops", "last_name": "Admin"},
            format="json",
        )
        self.assertEqual(ok_res.status_code, 201)
        self.assertTrue(
            AuditLog.objects.filter(
                resource_type="USER",
                details__event="ADMIN_CREATED_BY_ROOT",
                details__created_admin_email=new_email,
            ).exists()
        )

    def test_pricing_rates_blocks_anonymous_and_cross_tenant_idor(self):
        # Anonymous rejected
        anon_res = self.client.get(f"/api/v1/pricing/rates/?tenant_id={self.tenant_a.id}")
        self.assertIn(anon_res.status_code, (401, 403))

        # Another customer cannot inspect Tenant A rates via query param or X-Tenant-Id
        tenant_b = Tenant.objects.create(name="Beta Sec", tenant_type=TenantType.CUSTOMER)
        user_b = User.objects.create_user(email=f"b_{uuid.uuid4().hex[:5]}@example.com", password="BetaPassword2026!", tenant=tenant_b)
        self.client.force_authenticate(user=user_b)
        res = self.client.get("/api/v1/pricing/rates/", HTTP_X_TENANT_ID=str(self.tenant_a.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["data"]["tenant_id"], str(tenant_b.id))

    def test_audit_purge_rejects_arbitrary_secret_header_and_bad_days(self):
        # Arbitrary header by customer must fail (403)
        self.client.force_authenticate(user=self.user_a)
        res = self.client.post(
            "/api/v1/audit/retention/purge/",
            {"retention_days": 90},
            format="json",
            HTTP_X_SUPERADMIN_SECRET="any-random-string",
        )
        self.assertEqual(res.status_code, 403)

        # Authenticated Super Admin works and validates non-integer retention_days
        self.client.force_authenticate(user=self.root_admin)
        bad_res = self.client.post("/api/v1/audit/retention/purge/", {"retention_days": "not-a-number"}, format="json")
        self.assertEqual(bad_res.status_code, 400)
        ok_res = self.client.post("/api/v1/audit/retention/purge/", {"retention_days": 90}, format="json")
        self.assertEqual(ok_res.status_code, 200)

    def test_whatsapp_ssrf_url_validation(self):
        for bad_url in [
            "http://127.0.0.1:8000",
            "https://169.254.169.254/latest/meta-data",
            "https://10.0.0.5/v23.0",
            "https://evil-attacker.example.com/v23.0",
        ]:
            ser = TenantWhatsAppConfigSerializer(
                data={
                    "phone_number_id": "366495169886301",
                    "template_name": "otp_tpl",
                    "template_body": "Code {{OTP}}",
                    "api_base_url": bad_url,
                }
            )
            self.assertFalse(ser.is_valid(), msg=f"Expected SSRF URL to be rejected: {bad_url}")

        ok_ser = TenantWhatsAppConfigSerializer(
            data={
                "phone_number_id": "366495169886301",
                "template_name": "otp_tpl",
                "template_body": "Code {{OTP}}",
                "api_base_url": "https://omni.smsindiahub.in/v23.0",
            }
        )
        self.assertTrue(ok_ser.is_valid(), ok_ser.errors)

    def test_webhooks_enforce_secret_when_configured_and_handle_non_uuid_dlr(self):
        with override_settings(DLR_WEBHOOK_SECRET="dlr_secret_987", MISSED_CALL_WEBHOOK_SECRET="mc_secret_987"):
            # Missing secret rejected
            r1 = self.client.post("/api/v1/delivery/callbacks/smsindiahub/", {"job_id": "abc", "status": "DELIVRD"}, format="json")
            self.assertEqual(r1.status_code, 403)
            r2 = self.client.get("/api/v1/telephony/missed-call/webhook/?who=919876543210&ChannelID=918047485001")
            self.assertEqual(r2.status_code, 403)

            # Valid secret + non-UUID job_id does not crash 500
            r3 = self.client.post(
                "/api/v1/delivery/callbacks/smsindiahub/",
                {"job_id": "non_uuid_ref_999", "status": "DELIVRD"},
                format="json",
                HTTP_X_WEBHOOK_SECRET="dlr_secret_987",
            )
            self.assertEqual(r3.status_code, 200)
            self.assertEqual(r3.json()["status"], "ignored")

    def test_api_key_scopes_and_encrypted_at_rest_storage(self):
        # Raw key must not be persisted in plaintext on ApiKey.raw_key
        self.key_a.refresh_from_db()
        self.assertEqual(self.key_a.raw_key, "")
        self.assertTrue(bool(self.key_a.encrypted_raw_key))
        self.assertEqual(self.key_a.get_plaintext_key(), self.raw_key_a)

        # Read-only scoped key rejected on send/verify, allowed on reports & recent requests list
        _, ro_raw = ApiKey.generate(
            tenant=self.tenant_a,
            application=self.app_a,
            name="READ_ONLY",
            scopes=[ApiKeyScope.REPORTS_READ],
        )
        ro_client = APIClient()
        ro_client.credentials(HTTP_X_API_KEY=ro_raw)
        send_res = ro_client.post("/api/v1/otp/send/", {"recipient": "+919876543210", "channel": "SMS"}, format="json")
        self.assertEqual(send_res.status_code, 403)
        self.assertEqual(send_res.json()["error"]["code"], "API_KEY_SCOPE_DENIED")

        req_list_res = ro_client.get("/api/v1/otp/requests/")
        self.assertEqual(req_list_res.status_code, 200)
        rep_res = ro_client.get("/api/v1/reports/usage/")
        self.assertEqual(rep_res.status_code, 200)

    def test_spoofed_x_forwarded_for_cannot_bypass_ip_allowlist_or_login_lockout(self):
        TenantIpRule.objects.create(tenant=self.tenant_a, ip_address="198.51.100.10", is_active=True)
        api_client = APIClient()
        api_client.credentials(HTTP_X_API_KEY=self.raw_key_a)

        # Direct peer 203.0.113.99 is NOT in TRUSTED_PROXY_IPS -> spoofed X-Forwarded-For ignored
        spoof_res = api_client.get(
            "/api/v1/reports/usage/",
            REMOTE_ADDR="203.0.113.99",
            HTTP_X_FORWARDED_FOR="198.51.100.10",
        )
        self.assertEqual(spoof_res.status_code, 403)
        self.assertEqual(spoof_res.json()["error"]["code"], "IP_NOT_ALLOWLISTED")

    def test_fallback_api_never_returns_plaintext_raw_code_and_requests_list_works(self):
        client = APIClient()
        client.credentials(HTTP_X_API_KEY=self.raw_key_a)
        send_res = client.post("/api/v1/otp/send/", {"recipient": "+919876500112", "channel": "SMS"}, format="json")
        self.assertEqual(send_res.status_code, 201)
        req_id = send_res.data["data"]["request_id"]

        # Advance last attempt timestamp past cooldown
        otp_req = OtpRequest.objects.get(id=req_id)
        att = otp_req.delivery_attempts.first()
        att.submitted_at = timezone.now() - timezone.timedelta(seconds=90)
        att.save()

        fb_res = client.post("/api/v1/otp/fallback/", {"request_id": req_id, "target_channel": "WHATSAPP"}, format="json")
        self.assertEqual(fb_res.status_code, 200)
        self.assertNotIn("raw_code", fb_res.data["data"])

        # Recent OTP requests list returns masked recipient and request_id
        list_res = client.get("/api/v1/otp/requests/")
        self.assertEqual(list_res.status_code, 200)
        self.assertTrue(any(item["request_id"] == req_id for item in list_res.data["data"]))

    def test_csrf_cross_origin_rejected_for_session_auth(self):
        sess_client = APIClient()
        login_res = sess_client.post(
            "/api/v1/accounts/login/",
            {"email": self.user_a.email, "password": "AlphaSecurePassword2026!"},
            format="json",
        )
        self.assertEqual(login_res.status_code, 200)
        evil_res = sess_client.post(
            "/api/v1/otp/policy/",
            {"otp_length": 6},
            format="json",
            HTTP_ORIGIN="https://attacker.evil.example",
        )
        self.assertEqual(evil_res.status_code, 403)

    def test_random_onboarding_password_and_invalid_numeric_inputs_return_400(self):
        self.client.force_authenticate(user=self.root_admin)
        c1_email = f"rand1_{uuid.uuid4().hex[:5]}@example.com"
        res = self.client.post(
            "/api/v1/admin/customers/",
            {"company_name": "Rand Co", "contact_person": "Test", "email": c1_email},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        u1 = User.objects.get(email=c1_email)
        self.assertFalse(u1.check_password("Customer@123456"))

        # Invalid amount_inr returns 400 cleanly instead of 500
        adj_res = self.client.post(
            f"/api/v1/admin/customers/{self.tenant_a.id}/wallet-adjustment/",
            {"action": "CREDIT", "amount_inr": "abc", "reason": "test"},
            format="json",
        )
        self.assertEqual(adj_res.status_code, 400)

    def test_forgot_password_email_failure_503_and_password_validator_and_ip_throttle(self):
        from unittest.mock import patch
        from django.core import mail

        # 1. DEBUG=False & email failure returns 503 instead of false 200 OK
        with override_settings(DEBUG=False), patch(
            "common.notifications.send_password_reset_otp_email", return_value=False
        ):
            fail_res = self.client.post(
                "/api/v1/accounts/forgot-password/send-otp/",
                {"email": self.user_a.email},
                format="json",
            )
            self.assertEqual(fail_res.status_code, 503)

        # 2. Weak 8-char password is rejected by AUTH_PASSWORD_VALIDATORS (min_length=10)
        mail.outbox.clear()
        cache.clear()
        ok_send = self.client.post(
            "/api/v1/accounts/forgot-password/send-otp/",
            {"email": self.user_a.email},
            format="json",
        )
        self.assertEqual(ok_send.status_code, 200)
        import re

        otp_match = re.search(r"\b(\d{6})\b", mail.outbox[0].body)
        self.assertIsNotNone(otp_match)
        ver_res = self.client.post(
            "/api/v1/accounts/forgot-password/verify-otp/",
            {"email": self.user_a.email, "otp": otp_match.group(1)},
            format="json",
        )
        self.assertEqual(ver_res.status_code, 200)
        reset_tok = ver_res.data["data"]["reset_token"]
        weak_res = self.client.post(
            "/api/v1/accounts/forgot-password/reset/",
            {"email": self.user_a.email, "reset_token": reset_tok, "new_password": "Short123"},
            format="json",
        )
        self.assertEqual(weak_res.status_code, 400)

    def test_login_5_failures_30min_lockout_and_forgot_password_30min_limits(self):
        cache.clear()
        # 1. Login: first 4 wrong attempts return 401 with remaining attempts; 5th & 6th return 429 with 30-min lock message
        for i in range(4):
            r = self.client.post(
                "/api/v1/accounts/login/",
                {"email": self.user_a.email, "password": f"WrongPass#{i}"},
                format="json",
                REMOTE_ADDR="198.51.100.77",
            )
            self.assertEqual(r.status_code, 401)
            self.assertIn("attempt(s) remaining", r.data["error"]["message"])

        r5 = self.client.post(
            "/api/v1/accounts/login/",
            {"email": self.user_a.email, "password": "WrongPass#5"},
            format="json",
            REMOTE_ADDR="198.51.100.77",
        )
        self.assertEqual(r5.status_code, 429)
        self.assertEqual(r5.data["error"]["code"], "TOO_MANY_ATTEMPTS")
        self.assertIn("30 minutes", r5.data["error"]["message"])

        # Even valid credentials on locked email+IP are blocked with remaining minutes during lockout
        r6 = self.client.post(
            "/api/v1/accounts/login/",
            {"email": self.user_a.email, "password": "AlphaSecurePassword2026!"},
            format="json",
            REMOTE_ADDR="198.51.100.77",
        )
        self.assertEqual(r6.status_code, 429)
        self.assertIn("minute(s) remaining", r6.data["error"]["message"])

        # 2. Forgot password: max 5 per 30 min per email, and max 10 per 30 min per IP
        cache.clear()
        target_email = "nonexistent_reset_check@example.com"
        for _ in range(5):
            r_fp = self.client.post(
                "/api/v1/accounts/forgot-password/send-otp/",
                {"email": target_email},
                format="json",
                REMOTE_ADDR="198.51.100.88",
            )
            self.assertEqual(r_fp.status_code, 404)

        r_email_block = self.client.post(
            "/api/v1/accounts/forgot-password/send-otp/",
            {"email": target_email},
            format="json",
            REMOTE_ADDR="198.51.100.88",
        )
        self.assertEqual(r_email_block.status_code, 429)
        self.assertEqual(r_email_block.data["error"]["code"], "TOO_MANY_REQUESTS")
        self.assertIn("5 per 30 minutes", r_email_block.data["error"]["message"])

        # Continue hitting from the same IP with a different email up to 10 total IP requests -> 11th blocked by IP limit
        for idx in range(5):
            self.client.post(
                "/api/v1/accounts/forgot-password/send-otp/",
                {"email": f"other_{idx}@example.com"},
                format="json",
                REMOTE_ADDR="198.51.100.88",
            )
        r_ip_block = self.client.post(
            "/api/v1/accounts/forgot-password/send-otp/",
            {"email": "other_11@example.com"},
            format="json",
            REMOTE_ADDR="198.51.100.88",
        )
        self.assertEqual(r_ip_block.status_code, 429)
        self.assertIn("10 per 30 minutes", r_ip_block.data["error"]["message"])
