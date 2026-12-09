import re
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.applications.models import Application
from apps.otp.models import OtpRequest, OtpStatus
from apps.pricing.models import BillingUnit, ChannelType, ServicePrice
from apps.providers.models import TenantVoiceConfig, TenantWhatsAppConfig
from apps.templates.models import DltTemplate
from apps.tenants.models import Team, Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TestNotificationsTrafficForgotPasswordAndSecurity(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Super Admin
        self.admin_user = User.objects.filter(role=UserRole.SUPER_ADMIN).first()
        if not self.admin_user:
            self.admin_user = User.objects.create_superuser(
                email="superadmin.test@smsindiahub.in",
                password="StrongAdmin#Password99",
                first_name="Super",
                last_name="Admin",
            )
        else:
            self.admin_user.set_password("StrongAdmin#Password99")
            self.admin_user.save()

        # Team / Account Manager
        self.team_member = Team.objects.create(
            name="Priya Sharma",
            designation="Key Account Manager",
            email="priya.manager@smsindiahub.in",
            phone="+919988776655",
            is_active=True,
        )

        # Customer Tenant A & User A
        self.tenant_a = Tenant.objects.create(
            name="Alpha FinTech Pvt Ltd",
            company_name="Alpha FinTech Pvt Ltd",
            slug="alpha-fintech-test",
            contact_email="alpha@example.com",
            contact_phone="+919811111111",
            tenant_type=TenantType.CUSTOMER,
            assigned_team=self.team_member,
            manager_name="Priya Sharma",
            is_active=True,
        )
        self.user_a = User.objects.create_user(
            email="alpha@example.com",
            password="Alpha#SecretPassword1",
            first_name="Alpha",
            last_name="Owner",
            phone="+919811111111",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        self.wallet_a = WalletService.get_or_create_wallet(self.tenant_a)
        self.wallet_a.low_balance_alert_threshold_paise = 100000
        self.wallet_a.low_balance_alert_enabled = True
        self.wallet_a.save(update_fields=["low_balance_alert_threshold_paise", "low_balance_alert_enabled"])

        # Customer Tenant B & User B
        self.tenant_b = Tenant.objects.create(
            name="Beta Retail Corp",
            company_name="Beta Retail Corp",
            slug="beta-retail-test",
            contact_email="beta@example.com",
            contact_phone="+919822222222",
            tenant_type=TenantType.CUSTOMER,
            is_active=True,
        )
        self.user_b = User.objects.create_user(
            email="beta@example.com",
            password="Beta#SecretPassword2",
            first_name="Beta",
            last_name="Owner",
            phone="+919822222222",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_b,
        )
        WalletService.get_or_create_wallet(self.tenant_b)

        # Applications for Tenant A & Tenant B
        self.app_a = Application.objects.create(
            tenant=self.tenant_a,
            name="Alpha Prod",
            app_id="app_alpha_test_01",
            is_active=True,
        )
        self.app_b = Application.objects.create(
            tenant=self.tenant_b,
            name="Beta Prod",
            app_id="app_beta_test_02",
            is_active=True,
        )

        # Seed default prices
        for ch, p, s in [("SMS", 12, 20), ("WHATSAPP", 20, 30), ("VOICE", 25, 35), ("EMAIL", 3, 5)]:
            ServicePrice.objects.update_or_create(
                tenant=None,
                channel=ch,
                route="DEFAULT",
                defaults={
                    "purchase_price_paise": p,
                    "selling_price_paise": s,
                    "currency": "INR",
                    "unit": BillingUnit.PER_SUBMISSION,
                    "is_active": True,
                },
            )

    def test_security_rejects_forged_headers_and_backdoor_passwords(self):
        # Unauthenticated spoofed headers must be rejected on Admin endpoints
        res_admin = self.client.get(
            "/api/v1/admin/customers/",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
            HTTP_X_USER_ROLE="SUPER_ADMIN",
        )
        self.assertIn(res_admin.status_code, (401, 403))

        res_telephony = self.client.get(
            "/api/v1/admin/telephony/numbers/",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
            HTTP_X_USER_ROLE="SUPER_ADMIN",
        )
        self.assertIn(res_telephony.status_code, (401, 403))

        # Spoofed /accounts/me/ must return 401
        res_me = self.client.get(
            "/api/v1/accounts/me/",
            HTTP_X_USER_ROLE="SUPER_ADMIN",
            HTTP_X_USER_EMAIL=self.admin_user.email,
        )
        self.assertEqual(res_me.status_code, 401)

        # Unauthenticated provider email config must not fall back to Tenant.objects.first()
        res_email_cfg = self.client.get("/api/v1/providers/email-config/")
        self.assertIn(res_email_cfg.status_code, (401, 403))

        # Hardcoded fallback passwords must not log in real accounts
        res_backdoor_cust = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "alpha@example.com", "password": "Customer@123456"},
            format="json",
        )
        self.assertEqual(res_backdoor_cust.status_code, 401)

        res_backdoor_admin = self.client.post(
            "/api/v1/accounts/login/",
            {"email": self.admin_user.email, "password": "Admin@123456"},
            format="json",
        )
        self.assertEqual(res_backdoor_admin.status_code, 401)

    def test_template_api_keys_saved_and_masked_across_services(self):
        self.client.force_authenticate(user=self.user_a)

        # 1. SMS Template with API key
        sms_res = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "SMS OTP",
                "sender_header": "ALPHAF",
                "pe_id": "1001376214913784124",
                "category": "OTP",
                "dlt_template_id": "1007259412996365221",
                "template_body": "Your OTP is ##var##. ALPHAF",
                "channel": "SMS",
                "api_key": "sms_live_secret_998877",
            },
            format="json",
        )
        self.assertIn(sms_res.status_code, (200, 201))
        self.assertTrue(sms_res.data["data"]["has_api_key"])
        self.assertNotIn("sms_live_secret_998877", str(sms_res.data))

        # Re-saving without api_key preserves existing secret
        sms_res_2 = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "SMS OTP",
                "sender_header": "ALPHAF",
                "pe_id": "1001376214913784124",
                "category": "OTP",
                "dlt_template_id": "1007259412996365221",
                "template_body": "Updated OTP is ##var##. ALPHAF",
                "channel": "SMS",
                "api_key": "",
            },
            format="json",
        )
        self.assertEqual(sms_res_2.status_code, 200)
        tpl_obj = DltTemplate.objects.get(tenant=self.tenant_a, channel="SMS")
        self.assertEqual(tpl_obj.api_key, "sms_live_secret_998877")

        # 2. Voice Config with API key
        voice_res = self.client.post(
            "/api/v1/providers/voice-config/",
            {
                "caller_id": "+918047485001",
                "template_name": "voice_otp_alpha",
                "category": "OTP",
                "voice_lang": "en-IN",
                "voice_gender": "FEMALE",
                "speech_rate": "SLOW",
                "repeat_count": 2,
                "template_body": "Your verification code is {{OTP}}. Do not share it.",
                "api_key": "voice_gateway_key_5544",
            },
            format="json",
        )
        self.assertEqual(voice_res.status_code, 200)
        self.assertTrue(voice_res.data["data"]["has_api_key"])
        self.assertNotIn("voice_gateway_key_5544", str(voice_res.data))
        voice_cfg = TenantVoiceConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(voice_cfg.api_key, "voice_gateway_key_5544")

        # 3. WhatsApp Config preserves API key on blank update
        wa_res = self.client.post(
            "/api/v1/providers/whatsapp-config/",
            {
                "phone_number_id": "366495169886301",
                "waba_id": "2282574668978919",
                "category": "OTP",
                "template_name": "alpha_wa_otp",
                "template_lang": "en",
                "button_type": "COPY_CODE",
                "template_body": "Your WhatsApp OTP is {{OTP}}.",
                "api_key": "omni_wa_secret_112233",
            },
            format="json",
        )
        self.assertEqual(wa_res.status_code, 200)
        wa_res_blank = self.client.post(
            "/api/v1/providers/whatsapp-config/",
            {
                "phone_number_id": "366495169886301",
                "waba_id": "2282574668978919",
                "category": "OTP",
                "template_name": "alpha_wa_otp",
                "template_lang": "en",
                "button_type": "COPY_CODE",
                "template_body": "Your updated WhatsApp OTP is {{OTP}}.",
                "api_key": "",
            },
            format="json",
        )
        self.assertEqual(wa_res_blank.status_code, 200)
        wa_cfg = TenantWhatsAppConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(wa_cfg.api_key, "omni_wa_secret_112233")

    def test_admin_traffic_report_user_channel_and_calendar_filters(self):
        self.client.force_authenticate(user=self.admin_user)
        now = timezone.now()
        d1 = now - timedelta(days=2)
        d2 = now - timedelta(days=12)

        def create_otp_and_delivery(tenant, app, channel, delivered, ts):
            req = OtpRequest.objects.create(
                tenant=tenant,
                application=app,
                recipient="+919876543210",
                channel=channel,
                status=OtpStatus.VERIFIED if delivered else OtpStatus.REJECTED,
                hashed_otp="hash_dummy",
                expires_at=ts + timedelta(minutes=5),
            )
            OtpRequest.objects.filter(pk=req.pk).update(created_at=ts)

        create_otp_and_delivery(self.tenant_a, self.app_a, ChannelType.SMS, True, d1)
        create_otp_and_delivery(self.tenant_a, self.app_a, ChannelType.WHATSAPP, False, d1)
        create_otp_and_delivery(self.tenant_b, self.app_b, ChannelType.SMS, True, d1)
        create_otp_and_delivery(self.tenant_b, self.app_b, ChannelType.VOICE, True, d2)

        # 1. All users + All channels (30 days)
        res_all = self.client.get("/api/v1/admin/customers/traffic/?user_id=ALL&channel=ALL&days=30")
        self.assertEqual(res_all.status_code, 200)
        self.assertEqual(res_all.data["data"]["total_sent"], 4)
        self.assertEqual(res_all.data["data"]["total_delivered"], 3)
        self.assertEqual(res_all.data["data"]["total_failed"], 1)

        # 2. Specific channel across All Users
        res_sms = self.client.get("/api/v1/admin/customers/traffic/?user_id=ALL&channel=SMS&days=30")
        self.assertEqual(res_sms.status_code, 200)
        self.assertEqual(res_sms.data["data"]["total_sent"], 2)
        self.assertTrue(all(r["channel"] == "SMS" for r in res_sms.data["data"]["records"]))

        # 3. Specific user + All channels
        res_user_a = self.client.get(
            f"/api/v1/admin/customers/traffic/?user_id={self.tenant_a.id}&channel=ALL&days=30"
        )
        self.assertEqual(res_user_a.status_code, 200)
        self.assertEqual(res_user_a.data["data"]["total_sent"], 2)

        # 4. Calendar custom date range filtering (only recent 5 days, excludes d2 from 12 days ago)
        start_str = (now - timedelta(days=5)).date().isoformat()
        end_str = now.date().isoformat()
        res_dates = self.client.get(
            f"/api/v1/admin/customers/traffic/?user_id=ALL&channel=ALL&start_date={start_str}&end_date={end_str}"
        )
        self.assertEqual(res_dates.status_code, 200)
        self.assertEqual(res_dates.data["data"]["total_sent"], 3)

        # 5. CSV export includes User & Channel columns
        res_csv = self.client.get(
            f"/api/v1/admin/customers/traffic/?user_id=ALL&channel=ALL&start_date={start_str}&end_date={end_str}&export=csv"
        )
        self.assertEqual(res_csv.status_code, 200)
        csv_body = res_csv.content.decode("utf-8")
        self.assertIn("User Email", csv_body)
        self.assertIn("Alpha FinTech Pvt Ltd", csv_body)

    def test_email_notifications_account_creation_wallet_credit_debit_and_1week_alert(self):
        self.client.force_authenticate(user=self.admin_user)
        mail.outbox.clear()

        # 1. Account Creation sends onboarding credentials + manager + support details
        renewal_date = (timezone.localdate() + timedelta(days=5)).isoformat()
        with self.captureOnCommitCallbacks(execute=True):
            create_res = self.client.post(
                "/api/v1/admin/customers/",
                {
                    "company_name": "Gamma Cloud Apps",
                    "contact_person": "Rohan Verma",
                    "email": "rohan.gamma@example.com",
                    "phone": "+919833333333",
                    "password": "Gamma#Password123",
                    "initial_balance_inr": 2500,
                    "team_id": str(self.team_member.id),
                    "account_renewal_date": renewal_date,
                },
                format="json",
            )
        self.assertEqual(create_res.status_code, 201)
        gamma_tenant_id = create_res.data["data"]["id"]
        onboarding_mails = [m for m in mail.outbox if "Gamma#Password123" in m.body]
        self.assertEqual(len(onboarding_mails), 1)
        onboarding_mail = onboarding_mails[0]
        self.assertIn("rohan.gamma@example.com", onboarding_mail.to)
        self.assertIn("Gamma#Password123", onboarding_mail.body)
        self.assertIn("Priya Sharma", onboarding_mail.body)
        self.assertIn("+919988776655", onboarding_mail.body)
        self.assertIn("support@smsindiahub.in", onboarding_mail.body)

        # 2. Credit & Debit emails
        gamma_tenant = Tenant.objects.get(id=gamma_tenant_id)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            WalletService.credit_wallet(
                tenant=gamma_tenant,
                amount_paise=50000,  # ₹500
                reference_id="TEST_CREDIT_500",
                description="Top-up ₹500",
            )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("CREDITED", mail.outbox[0].body.upper())
        self.assertIn("500.00", mail.outbox[0].body)

        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            debit_res = self.client.post(
                f"/api/v1/admin/customers/{gamma_tenant_id}/wallet-adjustment/",
                {
                    "action": "debit",
                    "amount_inr": 2600,
                    "reason": "Manual reconciliation adjustment",
                },
                format="json",
            )
        self.assertEqual(debit_res.status_code, 200)
        bodies = "\n".join(m.body for m in mail.outbox)
        self.assertIn("2600.00", bodies)
        # Balance dropped from 3000 to 400 (below default 5000 low balance threshold) -> Low Balance alert sent
        self.assertIn("Low Wallet Balance", "".join(m.subject + m.body for m in mail.outbox))

        # 3. 1-week advance renewal & low wallet balance scheduled command (deduplicated once per renewal cycle)
        mail.outbox.clear()
        call_command("send_renewal_and_low_balance_alerts")
        gamma_alerts = [m for m in mail.outbox if "rohan.gamma@example.com" in m.to]
        self.assertEqual(len(gamma_alerts), 1)
        self.assertIn("Renewal & Wallet Reminder", gamma_alerts[0].subject)

        # Running again immediately does not duplicate
        mail.outbox.clear()
        call_command("send_renewal_and_low_balance_alerts")
        gamma_alerts_2 = [m for m in mail.outbox if "rohan.gamma@example.com" in m.to]
        self.assertEqual(len(gamma_alerts_2), 0)

    def test_forgot_password_otp_email_flow_and_unregistered_check(self):
        mail.outbox.clear()

        # 1. Unregistered email must NOT send OTP
        missing_res = self.client.post(
            "/api/v1/accounts/forgot-password/send-otp/",
            {"email": "nonexistent@example.com"},
            format="json",
        )
        self.assertEqual(missing_res.status_code, 404)
        self.assertEqual(missing_res.data["error"]["message"], "Email is not registered.")
        self.assertEqual(len(mail.outbox), 0)

        # 2. Registered email receives 6-digit OTP on email
        send_res = self.client.post(
            "/api/v1/accounts/forgot-password/send-otp/",
            {"email": "alpha@example.com"},
            format="json",
        )
        self.assertEqual(send_res.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"\b(\d{6})\b", mail.outbox[0].body)
        self.assertIsNotNone(match)
        otp_code = match.group(1)

        # 3. Wrong OTP fails verification
        wrong_res = self.client.post(
            "/api/v1/accounts/forgot-password/verify-otp/",
            {"email": "alpha@example.com", "otp": "000000" if otp_code != "000000" else "111111"},
            format="json",
        )
        self.assertEqual(wrong_res.status_code, 400)

        # 4. Valid OTP returns reset_token
        verify_res = self.client.post(
            "/api/v1/accounts/forgot-password/verify-otp/",
            {"email": "alpha@example.com", "otp": otp_code},
            format="json",
        )
        self.assertEqual(verify_res.status_code, 200)
        reset_token = verify_res.data["data"]["reset_token"]
        self.assertTrue(len(reset_token) > 10)

        # 5. Reset password updates credential & allows login with new password
        reset_res = self.client.post(
            "/api/v1/accounts/forgot-password/reset/",
            {
                "email": "alpha@example.com",
                "reset_token": reset_token,
                "new_password": "BrandNew#Password777",
            },
            format="json",
        )
        self.assertEqual(reset_res.status_code, 200)

        # Old password rejected, new password succeeds
        old_login = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "alpha@example.com", "password": "Alpha#SecretPassword1"},
            format="json",
        )
        self.assertEqual(old_login.status_code, 401)

        new_login = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "alpha@example.com", "password": "BrandNew#Password777"},
            format="json",
        )
        self.assertEqual(new_login.status_code, 200)

    def test_last_3_months_csv_export(self):
        self.client.force_authenticate(user=self.user_a)
        now = timezone.now()
        req_recent = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543210",
            channel=ChannelType.SMS,
            status=OtpStatus.VERIFIED,
            hashed_otp="h1",
            expires_at=now + timedelta(minutes=5),
        )
        OtpRequest.objects.filter(pk=req_recent.pk).update(created_at=now - timedelta(days=10))

        req_old = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876500000",
            channel=ChannelType.SMS,
            status=OtpStatus.VERIFIED,
            hashed_otp="h2",
            expires_at=now + timedelta(minutes=5),
        )
        OtpRequest.objects.filter(pk=req_old.pk).update(created_at=now - timedelta(days=110))

        res = self.client.get("/api/v1/reports/export/?days=90")
        self.assertEqual(res.status_code, 200)
        self.assertIn("otp_activity_last_3_months.csv", res["Content-Disposition"])
        csv_text = res.content.decode("utf-8")
        self.assertIn(str(req_recent.id), csv_text)
        self.assertNotIn(str(req_old.id), csv_text)

    def test_missed_call_get_webhook_params_and_strict_assigned_did_isolation(self):
        from apps.telephony.models import MissedCallNumber

        did_a = MissedCallNumber.objects.create(
            phone_number="+918047771111",
            provider_name="AIRTEL",
            assigned_tenant=self.tenant_a,
            is_active=True,
        )
        MissedCallNumber.objects.create(
            phone_number="+918047772222",
            provider_name="JIO",
            assigned_tenant=self.tenant_b,
            is_active=True,
        )

        # Inbound GET webhook calls for Tenant A and Tenant B DIDs
        res_wh_a = self.client.get(
            "/api/v1/telephony/missed-call/webhook/"
            "?who=%2B919811223344&ChannelID=%2B918047771111&Circle=DL&Operator=AIRTEL&DateTime=2026-12-01T12:00:00Z"
        )
        self.assertEqual(res_wh_a.status_code, 200)
        self.assertEqual(res_wh_a.data["assigned_number"], did_a.phone_number)

        res_wh_b = self.client.get(
            "/api/v1/telephony/missed-call/webhook/"
            "?who=%2B919899999999&ChannelID=%2B918047772222&Circle=MH&Operator=JIO&DateTime=2026-12-01T12:01:00Z"
        )
        self.assertEqual(res_wh_b.status_code, 200)

        # User A sees ONLY DID A events + pagination metadata
        self.client.force_authenticate(user=self.user_a)
        rec_res = self.client.get("/api/v1/telephony/missed-call/records/?events_page=1&events_page_size=1")
        self.assertEqual(rec_res.status_code, 200)
        events = rec_res.data["data"]["inbound_events"]
        self.assertEqual(len(events), 1)
        self.assertEqual(rec_res.data["data"]["inbound_events_total_count"], 1)
        self.assertEqual(events[0]["called_number"], "+918047771111")
        self.assertEqual(events[0]["caller_number"], "+919811223344")
        self.assertEqual(events[0]["circle"], "DL")
        self.assertEqual(events[0]["operator"], "AIRTEL")

        # Reassign DID A from Tenant A to Tenant B via sync_missed_call_number:
        # Tenant A mirror must clear, and Tenant B must NOT see Tenant A's earlier caller.
        self.tenant_a.assigned_missed_call_number = "+918047771111"
        self.tenant_a.save(update_fields=["assigned_missed_call_number", "updated_at"])
        self.tenant_b.assigned_missed_call_number = "+918047771111"
        self.tenant_b.sync_missed_call_number()
        self.tenant_b.save(update_fields=["assigned_missed_call_number", "updated_at"])
        self.tenant_a.refresh_from_db()
        self.assertEqual(self.tenant_a.assigned_missed_call_number, "")

        # New call on reassigned DID B -> Tenant B sees ONLY the new call (919800001111)
        # Includes carrier control chars (%0D and %00 NUL byte) to verify safe DB persistence.
        self.client.force_authenticate(user=None)
        res_wh_new = self.client.get(
            "/api/v1/telephony/missed-call/webhook/"
            "?who=919800001111&ChannelID=8047771111&Circle=Kerala%0D&Operator=%00&DateTime=2026-12-07 16:00:00"
        )
        self.assertEqual(res_wh_new.status_code, 200)
        self.client.force_authenticate(user=self.user_b)
        rec_b = self.client.get("/api/v1/telephony/missed-call/records/")
        self.assertEqual(rec_b.status_code, 200)
        events_b = rec_b.data["data"]["inbound_events"]
        callers_b = [e["caller_number"] for e in events_b]
        self.assertIn("919800001111", callers_b)
        self.assertNotIn("+919811223344", callers_b)
        new_ev = next(e for e in events_b if e["caller_number"] == "919800001111")
        self.assertEqual(new_ev["circle"], "Kerala")
        self.assertEqual(new_ev["operator"], "")

        # Re-saving same tenant via sync_missed_call_number must preserve assigned_at and earlier events
        self.tenant_b.sync_missed_call_number()
        rec_b_after_resave = self.client.get("/api/v1/telephony/missed-call/records/")
        self.assertEqual(rec_b_after_resave.status_code, 200)
        self.assertIn(
            "919800001111",
            [e["caller_number"] for e in rec_b_after_resave.data["data"]["inbound_events"]],
        )

        # Two repeat calls from the same caller with date-only DateTime must BOTH persist
        self.client.force_authenticate(user=None)
        r_date_1 = self.client.get(
            "/api/v1/telephony/missed-call/webhook/"
            "?who=919800002222&ChannelID=8047771111&Circle=MP&Operator=JIO&DateTime=20261208"
        )
        r_date_2 = self.client.get(
            "/api/v1/telephony/missed-call/webhook/"
            "?who=919800002222&ChannelID=8047771111&Circle=MP&Operator=JIO&DateTime=20261208"
        )
        self.assertEqual(r_date_1.status_code, 200)
        self.assertEqual(r_date_2.status_code, 200)
        self.client.force_authenticate(user=self.user_b)
        rec_b_repeat = self.client.get("/api/v1/telephony/missed-call/records/")
        repeat_events = [e for e in rec_b_repeat.data["data"]["inbound_events"] if e["caller_number"] == "919800002222"]
        self.assertEqual(len(repeat_events), 2)
        self.assertTrue(all(ev["verified"] for ev in repeat_events))

        # Backfill helper converts older unlinked InboundCallEvents to VERIFIED without touching wallet
        import uuid
        from importlib import import_module
        from django.apps import apps
        from apps.telephony.models import InboundCallEvent

        legacy_ev = InboundCallEvent.objects.create(
            called_number="+918047771111",
            caller_number="919800003333",
            provider_call_id=f"LEGACY-{uuid.uuid4().hex[:8]}",
            provider_name="AIRTEL",
            call_status="MISSED",
            is_processed=True,
            verification_request=None,
        )
        mig = import_module("apps.telephony.migrations.0002_verify_existing_inbound_calls")
        mig.backfill_inbound_calls_as_verified(apps, None)
        legacy_ev.refresh_from_db()
        self.assertIsNotNone(legacy_ev.verification_request_id)
        self.assertEqual(legacy_ev.verification_request.status, "VERIFIED")

    def test_primary_and_fallback_channel_priority_routing(self):
        from apps.otp.models import OtpPolicy

        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=50000,
            reference_id="ROUTE_TEST_TOPUP",
            description="Top-up for fallback routing test",
        )
        self.client.force_authenticate(user=self.user_a)

        # User configures WHATSAPP as Primary and VOICE -> EMAIL as fallback order
        patch_res = self.client.patch(
            "/api/v1/otp/policy/",
            {
                "primary_channel": "WHATSAPP",
                "fallback_channels": ["VOICE", "EMAIL"],
                "cooldown_seconds": 15,
            },
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["data"]["primary_channel"], "WHATSAPP")
        self.assertEqual(patch_res.data["data"]["fallback_channels"], ["VOICE", "EMAIL"])

        # Send OTP without specifying channel -> defaults to user's Primary (WHATSAPP)
        send_res = self.client.post(
            "/api/v1/otp/send/",
            {"recipient": "+919876543210"},
            format="json",
        )
        self.assertEqual(send_res.status_code, 201)
        self.assertEqual(send_res.data["data"]["channel"], "WHATSAPP")
        req_id = send_res.data["data"]["request_id"]

        # Set cooldown elapsed in DB and trigger Auto Fallback (omitting target_channel -> picks VOICE)
        OtpPolicy.objects.filter(tenant=self.tenant_a, is_default=True).update(cooldown_seconds=0)
        fb_res = self.client.post(
            "/api/v1/otp/fallback/",
            {"request_id": req_id},
            format="json",
        )
        self.assertEqual(fb_res.status_code, 200)
        self.assertEqual(fb_res.data["data"]["fallback_channel"], "VOICE")

    def test_sendgrid_email_config_preserves_key_on_blank_update(self):
        from apps.providers.models import TenantEmailConfig

        self.client.force_authenticate(user=self.user_a)
        res1 = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "api_key": "SG.test_live_secret_98765",
                "from_email": "otp@alphafintech.in",
                "from_name": "Alpha FinTech",
                "template_id": "d-alpha111",
            },
            format="json",
        )
        self.assertEqual(res1.status_code, 200)
        self.assertTrue(res1.data["data"]["has_api_key"])

        res2 = self.client.post(
            "/api/v1/providers/email-config/",
            {
                "api_key": "",
                "from_email": "otp@alphafintech.in",
                "template_id": "d-alpha222",
            },
            format="json",
        )
        self.assertEqual(res2.status_code, 200)
        cfg = TenantEmailConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(cfg.api_key, "SG.test_live_secret_98765")
        self.assertEqual(cfg.template_id, "d-alpha222")

    def test_sms_adapter_loads_tenant_template_api_key_and_14_digit_dlt_id(self):
        from apps.providers.adapters.smsindiahub_live import SmsIndiaHubLiveAdapter
        from apps.providers.factory import ProviderFactory

        self.client.force_authenticate(user=self.user_a)
        res = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "SMS OTP",
                "sender_header": "ALPHAF",
                "pe_id": "1001376214913784124",
                "category": "OTP",
                "dlt_template_id": "10072594129963",  # 14-digit DLT ID (aligned 10-24)
                "template_body": "Your OTP is ##var##. ALPHAF",
                "channel": "SMS",
                "api_key": "live_sms_secret_key_777",
            },
            format="json",
        )
        self.assertIn(res.status_code, (200, 201))

        adapter = ProviderFactory.get_adapter("SMS", tenant=self.tenant_a)
        self.assertIsInstance(adapter, SmsIndiaHubLiveAdapter)
        self.assertEqual(adapter.api_key, "live_sms_secret_key_777")
        self.assertEqual(adapter.sender_id, "ALPHAF")
        self.assertEqual(adapter.default_template_id, "10072594129963")
        self.assertTrue(SmsIndiaHubLiveAdapter.validate_dlt_parameters("ALPHAF", "10072594129963"))

        # Verify UsageReportView returns per-channel rows
        OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543210",
            channel=ChannelType.SMS,
            status=OtpStatus.VERIFIED,
            hashed_otp="h_sms",
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        u_res = self.client.get("/api/v1/reports/usage/")
        self.assertEqual(u_res.status_code, 200)
        rows = u_res.data["data"]["channel_rows"]
        self.assertTrue(any(r["channel"] == "SMS" and r["total_requests"] >= 1 for r in rows))
