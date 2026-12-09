import json
import uuid
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pytest
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey, ApiKeyAction, ApiKeyHistory, TenantIpRule
from apps.applications.models import Application
from apps.audit.models import AuditLog
from apps.otp.models import OtpRequest, OtpStatus
from apps.pricing.models import BillingUnit, ChannelType, ServicePrice
from apps.telephony.models import MissedCallNumber, MissedCallVerificationRequest, VerificationStatus
from apps.templates.models import DltTemplate, TemplateStatus
from apps.tenants.models import Tenant, TenantType
from apps.wallet.models import RechargeRequest, RechargeStatus, TransactionType, WalletTransaction
from apps.wallet.services import WalletService


@pytest.mark.django_db
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TestCRMAuditFixes(TestCase):
    def setUp(self):
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:6]

        self.admin_user = User.objects.create_superuser(
            email=f"crm_admin_{suffix}@smsindiahub.in",
            password="SuperStrongAdmin#2026",
            first_name="CRM",
            last_name="Admin",
        )
        self.tenant_a = Tenant.objects.create(
            name=f"CRM Alpha {suffix}",
            company_name=f"CRM Alpha Pvt Ltd {suffix}",
            slug=f"crm-alpha-{suffix}",
            contact_email=f"alpha_{suffix}@example.com",
            tenant_type=TenantType.CUSTOMER,
            account_renewal_date=timezone.localdate() + timedelta(days=4),
            is_active=True,
        )
        self.user_a = User.objects.create_user(
            email=f"alpha_{suffix}@example.com",
            password="CustomerStrong#2026",
            first_name="Alpha",
            last_name="User",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        self.app_a = Application.objects.create(
            tenant=self.tenant_a,
            name="Alpha App",
            app_id=f"app_crm_a_{suffix}",
            is_active=True,
        )
        self.key_a, self.raw_key_a = ApiKey.generate(
            tenant=self.tenant_a,
            application=self.app_a,
            name="API KEY",
        )

        self.tenant_b = Tenant.objects.create(
            name=f"CRM Beta {suffix}",
            company_name=f"CRM Beta Corp {suffix}",
            slug=f"crm-beta-{suffix}",
            contact_email=f"beta_{suffix}@example.com",
            tenant_type=TenantType.CUSTOMER,
            is_active=True,
        )
        self.user_b = User.objects.create_user(
            email=f"beta_{suffix}@example.com",
            password="CustomerStrong#2026",
            first_name="Beta",
            last_name="User",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_b,
        )

        self.wallet_a = WalletService.get_or_create_wallet(self.tenant_a)
        self.wallet_a.low_balance_alert_threshold_paise = 500000
        self.wallet_a.low_balance_alert_enabled = True
        self.wallet_a.save(update_fields=["low_balance_alert_threshold_paise", "low_balance_alert_enabled"])
        WalletService.get_or_create_wallet(self.tenant_b)

        for ch, p, s in [
            (ChannelType.SMS, 12, 20),
            (ChannelType.WHATSAPP, 20, 25),
            (ChannelType.VOICE, 25, 35),
            (ChannelType.EMAIL, 3, 5),
            (ChannelType.MISSED_CALL, 10, 15),
        ]:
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

        ServicePrice.objects.create(
            tenant=self.tenant_a,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=10,
            selling_price_paise=16,
            currency="INR",
            unit=BillingUnit.PER_SUBMISSION,
            is_active=True,
        )

    def test_template_company_name_and_admin_moderation(self):
        tpl = DltTemplate.objects.create(
            tenant=self.tenant_a,
            template_name="Login OTP",
            pe_id="1001376214913784124",
            category="OTP",
            dlt_template_id="1007259412996365221",
            sender_header="IIDMTB",
            channel=ChannelType.SMS,
            template_body="Your login OTP is {#var#}.",
        )

        # Customer cannot moderate template status
        self.client.force_authenticate(user=self.user_a)
        res_cust_patch = self.client.patch(
            f"/api/v1/templates/{tpl.id}/",
            {"status": "REJECTED", "is_active": False},
            format="json",
        )
        self.assertEqual(res_cust_patch.status_code, 403)

        # Super Admin sees company_name & tenant_id and can moderate status
        self.client.force_authenticate(user=self.admin_user)
        res_list = self.client.get("/api/v1/templates/")
        self.assertEqual(res_list.status_code, 200)
        matching = [t for t in res_list.data["data"] if t["id"] == str(tpl.id)]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["company_name"], self.tenant_a.company_name)
        self.assertEqual(str(matching[0]["tenant_id"]), str(self.tenant_a.id))

        res_patch = self.client.patch(
            f"/api/v1/templates/{tpl.id}/",
            {"status": "REJECTED", "is_active": False},
            format="json",
        )
        self.assertEqual(res_patch.status_code, 200)
        self.assertEqual(res_patch.data["data"]["status"], TemplateStatus.REJECTED)
        self.assertFalse(res_patch.data["data"]["is_active"])
        self.assertTrue(AuditLog.objects.filter(resource_type="TEMPLATE", resource_id=str(tpl.id)).exists())

    def test_recharge_request_customer_list_and_admin_approve_reject(self):
        utr_ok = f"UTROK{uuid.uuid4().hex[:8].upper()}"
        utr_rej = f"UTRREJ{uuid.uuid4().hex[:8].upper()}"

        self.client.force_authenticate(user=self.user_a)
        res_post1 = self.client.post(
            "/api/v1/wallet/recharge-requests/",
            {"amount_inr": "1500.00", "payment_reference_utr": utr_ok, "payment_mode": "BANK_TRANSFER"},
            format="json",
        )
        self.assertEqual(res_post1.status_code, 201)
        rr_ok_id = res_post1.data["data"]["id"]

        res_post2 = self.client.post(
            "/api/v1/wallet/recharge-requests/",
            {"amount_inr": "500.00", "payment_reference_utr": utr_rej, "payment_mode": "UPI"},
            format="json",
        )
        self.assertEqual(res_post2.status_code, 201)
        rr_rej_id = res_post2.data["data"]["id"]

        # Customer GET lists own recharge requests
        res_cust_list = self.client.get("/api/v1/wallet/recharge-requests/")
        self.assertEqual(res_cust_list.status_code, 200)
        self.assertEqual(len(res_cust_list.data["data"]), 2)

        # Customer blocked from Admin queue
        res_forbidden = self.client.get("/api/v1/admin/customers/recharge-requests/")
        self.assertEqual(res_forbidden.status_code, 403)

        # Admin lists PENDING and approves first, rejects second
        self.client.force_authenticate(user=self.admin_user)
        res_admin_list = self.client.get("/api/v1/admin/customers/recharge-requests/?status=PENDING")
        self.assertEqual(res_admin_list.status_code, 200)
        self.assertGreaterEqual(res_admin_list.data["data"]["pending_count"], 2)

        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            res_approve = self.client.post(
                f"/api/v1/admin/customers/recharge-requests/{rr_ok_id}/action/",
                {"action": "approve", "review_notes": "Matched statement"},
                format="json",
            )
        self.assertEqual(res_approve.status_code, 200)
        self.assertEqual(res_approve.data["data"]["status"], RechargeStatus.APPROVED)
        # Exactly one credit email (no duplicate email from WalletService.credit_wallet + view)
        self.assertEqual(len(mail.outbox), 1)

        self.wallet_a.refresh_from_db()
        self.assertEqual(self.wallet_a.balance_paise, 150000)

        # Re-approving an already approved request is rejected
        res_double = self.client.post(
            f"/api/v1/admin/customers/recharge-requests/{rr_ok_id}/action/",
            {"action": "approve"},
            format="json",
        )
        self.assertEqual(res_double.status_code, 400)

        res_reject = self.client.post(
            f"/api/v1/admin/customers/recharge-requests/{rr_rej_id}/action/",
            {"action": "reject", "review_notes": "UTR not found"},
            format="json",
        )
        self.assertEqual(res_reject.status_code, 200)
        self.assertEqual(res_reject.data["data"]["status"], RechargeStatus.REJECTED)
        self.wallet_a.refresh_from_db()
        self.assertEqual(self.wallet_a.balance_paise, 150000)

    def test_admin_traffic_excludes_active_unverified_and_supports_missed_call_reporting(self):
        did = MissedCallNumber.objects.create(
            phone_number=f"+918047{uuid.uuid4().hex[:6]}",
            assigned_tenant=self.tenant_a,
            assigned_at=timezone.now(),
            is_active=True,
        )
        # 1 ACTIVE (awaiting OTP code entry -> must NOT be counted as delivered)
        OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543210",
            channel=ChannelType.SMS,
            status=OtpStatus.ACTIVE,
            hashed_otp="h1",
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        # 1 VERIFIED SMS
        OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543211",
            channel=ChannelType.SMS,
            status=OtpStatus.VERIFIED,
            hashed_otp="h2",
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        # 1 VERIFIED Missed Call
        MissedCallVerificationRequest.objects.create(
            tenant=self.tenant_a,
            recipient_phone="+919876543212",
            assigned_number=did,
            status=VerificationStatus.VERIFIED,
            validity_seconds=300,
            expires_at=timezone.now() + timedelta(minutes=5),
            verified_at=timezone.now(),
        )

        self.client.force_authenticate(user=self.admin_user)
        res_traffic = self.client.get(f"/api/v1/admin/customers/traffic/?user_id={self.tenant_a.id}&channel=ALL&days=30")
        self.assertEqual(res_traffic.status_code, 200)
        self.assertEqual(res_traffic.data["data"]["total_sent"], 3)
        self.assertEqual(res_traffic.data["data"]["total_delivered"], 2)  # Verified SMS + Verified MissedCall (not ACTIVE!)

        # Customer Reporting includes MISSED_CALL channel and ?days=7
        self.client.force_authenticate(user=self.user_a)
        res_usage = self.client.get("/api/v1/reports/usage/?days=7")
        self.assertEqual(res_usage.status_code, 200)
        self.assertEqual(res_usage.data["data"]["total_requests"], 3)
        self.assertEqual(res_usage.data["data"]["verified_count"], 2)
        channels = {r["channel"]: r for r in res_usage.data["data"]["channel_rows"]}
        self.assertIn("MISSED_CALL", channels)
        self.assertEqual(channels["MISSED_CALL"]["verified_count"], 1)

        # CSV Export also includes MISSED_CALL rows
        res_csv = self.client.get("/api/v1/reports/export/?days=30")
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn("MISSED_CALL", res_csv.content.decode("utf-8"))

    def test_admin_did_assign_unassign_syncs_tenant_number_and_credit_sum_exact(self):
        # Add second user to tenant_a to confirm credit-list aggregate doesn't double-sum via JOIN
        User.objects.create_user(
            email=f"alpha2_{uuid.uuid4().hex[:6]}@example.com",
            password="CustomerStrong#2026",
            first_name="AlphaTwo",
            last_name="Member",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=25000,
            reference_id=f"SUM_CHECK_{uuid.uuid4().hex[:6]}",
            description="MultiUserCreditCheck",
        )
        # Reserve and capture per-message OTP billing funds -> must NOT appear in Admin Credit List
        WalletService.reserve_funds(
            tenant=self.tenant_a,
            amount_paise=25,
            reference_id=f"OTP_RES_{uuid.uuid4().hex[:6]}",
            description="Per-message reservation",
        )
        WalletService.capture_reservation(
            tenant=self.tenant_a,
            amount_paise=25,
            reference_id=WalletTransaction.objects.filter(
                tenant=self.tenant_a, transaction_type=TransactionType.RESERVATION
            )
            .order_by("-created_at")
            .first()
            .reference_id,
            description="Per-message capture",
        )
        WalletService.reserve_funds(
            tenant=self.tenant_a,
            amount_paise=30,
            reference_id=f"OTP_REL_{uuid.uuid4().hex[:6]}",
            description="Per-message release reserve",
        )
        WalletService.release_reservation(
            tenant=self.tenant_a,
            amount_paise=30,
            reference_id=WalletTransaction.objects.filter(
                tenant=self.tenant_a, transaction_type=TransactionType.RESERVATION
            )
            .order_by("-created_at")
            .first()
            .reference_id,
            description="Per-message release",
        )
        wallet_a = self.tenant_a.wallet
        wallet_a.refresh_from_db()
        wallet_a.balance_paise -= 5000
        wallet_a.save(update_fields=["balance_paise", "updated_at"])
        WalletTransaction.objects.create(
            wallet=wallet_a,
            tenant=self.tenant_a,
            transaction_type=TransactionType.DEBIT,
            amount_paise=5000,
            balance_after_paise=wallet_a.balance_paise,
            reserved_after_paise=wallet_a.reserved_paise,
            reference_id=f"ADMIN_ADJ_{uuid.uuid4().hex[:6]}",
            description="Admin debit adjustment",
        )

        self.client.force_authenticate(user=self.admin_user)
        res_credit = self.client.get("/api/v1/admin/customers/credit-list/?search=AlphaTwo")
        self.assertEqual(res_credit.status_code, 200)
        self.assertEqual(res_credit.data["data"]["total_added_inr"], "250.00")
        self.assertEqual(res_credit.data["data"]["total_reduced_inr"], "50.00")
        self.assertEqual(res_credit.data["data"]["total_count"], 2)
        tx_types = {r["transaction_type"] for r in res_credit.data["data"]["records"]}
        self.assertEqual(tx_types, {"CREDIT", "DEBIT"})

        res_added = self.client.get("/api/v1/admin/customers/credit-list/?search=AlphaTwo&type=ADDED")
        self.assertEqual(res_added.status_code, 200)
        self.assertEqual(res_added.data["data"]["total_count"], 1)
        self.assertEqual(res_added.data["data"]["records"][0]["transaction_type"], "CREDIT")

        res_reduced = self.client.get("/api/v1/admin/customers/credit-list/?search=AlphaTwo&type=REDUCED")
        self.assertEqual(res_reduced.status_code, 200)
        self.assertEqual(res_reduced.data["data"]["total_count"], 1)
        self.assertEqual(res_reduced.data["data"]["records"][0]["transaction_type"], "DEBIT")

        # Register DID assigned to tenant_a -> mirrors on tenant_a.assigned_missed_call_number
        did_phone = f"+918049{uuid.uuid4().hex[:6]}"
        res_reg = self.client.post(
            "/api/v1/admin/telephony/numbers/",
            {"phone_number": did_phone, "assigned_tenant": str(self.tenant_a.id)},
            format="json",
        )
        self.assertEqual(res_reg.status_code, 201)
        did_id = res_reg.data["data"]["id"]
        self.tenant_a.refresh_from_db()
        self.assertEqual(self.tenant_a.assigned_missed_call_number, did_phone)

        # Reassign DID from tenant_a to tenant_b -> clears tenant_a, sets tenant_b
        res_reassign = self.client.post(
            f"/api/v1/admin/telephony/numbers/{did_id}/assign/",
            {"tenant_id": str(self.tenant_b.id)},
            format="json",
        )
        self.assertEqual(res_reassign.status_code, 200)
        self.tenant_a.refresh_from_db()
        self.tenant_b.refresh_from_db()
        self.assertEqual(self.tenant_a.assigned_missed_call_number, "")
        self.assertEqual(self.tenant_b.assigned_missed_call_number, did_phone)

        # Unassign DID -> clears tenant_b
        res_unassign = self.client.post(
            f"/api/v1/admin/telephony/numbers/{did_id}/assign/",
            {"tenant_id": None},
            format="json",
        )
        self.assertEqual(res_unassign.status_code, 200)
        self.tenant_b.refresh_from_db()
        self.assertEqual(self.tenant_b.assigned_missed_call_number, "")

    def test_admin_customer_list_credit_aggregates_and_alerts_sweep(self):
        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=10000,
            reference_id=f"CRM_CRED_{uuid.uuid4().hex[:6]}",
            description="Test credit",
        )
        self.client.force_authenticate(user=self.admin_user)

        res_custs = self.client.get("/api/v1/admin/customers/")
        self.assertEqual(res_custs.status_code, 200)
        row_a = next(c for c in res_custs.data["data"] if c["id"] == str(self.tenant_a.id))
        self.assertEqual(row_a["custom_pricing_count"], 1)
        self.assertEqual(row_a["days_until_renewal"], 4)

        res_credit = self.client.get("/api/v1/admin/customers/credit-list/?search=Test credit")
        self.assertEqual(res_credit.status_code, 200)
        self.assertGreaterEqual(res_credit.data["data"]["total_count"], 1)

        res_alerts_get = self.client.get("/api/v1/admin/customers/run-alerts/")
        self.assertEqual(res_alerts_get.status_code, 200)
        self.assertGreaterEqual(res_alerts_get.data["data"]["renewals_due_7d"], 1)
        self.assertGreaterEqual(res_alerts_get.data["data"]["low_balance_accounts"], 1)

        res_alerts_post = self.client.post("/api/v1/admin/customers/run-alerts/", {}, format="json")
        self.assertEqual(res_alerts_post.status_code, 200)
        self.assertGreaterEqual(res_alerts_post.data["data"]["renewal_reminders_sent"], 1)

    def test_api_key_revoke_actor_and_ip_rules_crud_isolation(self):
        self.client.force_authenticate(user=self.user_a)
        res_ip1 = self.client.post(
            "/api/v1/api-keys/ip-rules/",
            {"ip_address": "203.0.113.45", "description": "Prod API"},
            format="json",
        )
        self.assertEqual(res_ip1.status_code, 201)
        rule_id = res_ip1.data["data"]["id"]

        # Duplicate IP cleanly returns 400 validation error
        res_ip_dup = self.client.post(
            "/api/v1/api-keys/ip-rules/",
            {"ip_address": "203.0.113.45", "description": "Dup"},
            format="json",
        )
        self.assertEqual(res_ip_dup.status_code, 400)

        # Tenant B cannot delete Tenant A's IP rule (IDOR guard)
        self.client.force_authenticate(user=self.user_b)
        res_idor = self.client.delete(f"/api/v1/api-keys/ip-rules/{rule_id}/")
        self.assertEqual(res_idor.status_code, 404)

        # Tenant A can delete own IP rule and revoke key with actor attribution
        self.client.force_authenticate(user=self.user_a)
        res_del = self.client.delete(f"/api/v1/api-keys/ip-rules/{rule_id}/")
        self.assertEqual(res_del.status_code, 200)
        self.assertFalse(TenantIpRule.objects.filter(id=rule_id).exists())

        res_rev = self.client.post(f"/api/v1/api-keys/{self.key_a.id}/revoke/", {}, format="json")
        self.assertEqual(res_rev.status_code, 200)
        hist = ApiKeyHistory.objects.filter(api_key=self.key_a, action=ApiKeyAction.REVOKED).first()
        self.assertIsNotNone(hist)
        self.assertEqual(hist.user_email, self.user_a.email)

    def test_wallet_admin_scope_excludes_message_charges(self):
        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=50000,
            reference_id=f"ADM_CR_{uuid.uuid4().hex[:6]}",
            description="Admin manual credit",
        )
        otp_ref = f"OTP_MSG_{uuid.uuid4().hex[:6]}"
        WalletService.reserve_funds(
            tenant=self.tenant_a,
            amount_paise=20,
            reference_id=otp_ref,
            description="OTP SMS reservation",
        )
        WalletService.capture_reservation(
            tenant=self.tenant_a,
            amount_paise=20,
            reference_id=otp_ref,
            description="OTP SMS capture",
        )
        self.client.force_authenticate(user=self.user_a)
        res_admin_scope = self.client.get("/api/v1/wallet/transactions/?scope=admin")
        self.assertEqual(res_admin_scope.status_code, 200)
        txs = res_admin_scope.data["data"]["transactions"]
        self.assertEqual(len(txs), 1)
        self.assertEqual(txs[0]["transaction_type"], "CREDIT")

    def test_reports_transactions_and_channel_filter_five_services(self):
        from apps.pricing.models import AppliedPriceSnapshot
        from apps.telephony.models import MissedCallNumber

        did = MissedCallNumber.objects.create(
            phone_number=f"+918048{uuid.uuid4().hex[:6]}",
            assigned_tenant=self.tenant_a,
            is_active=True,
        )
        price_sms = ServicePrice.objects.create(
            tenant=self.tenant_a,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=22,
            currency="INR",
            unit=BillingUnit.PER_SUBMISSION,
            is_active=True,
        )
        snap_sms = AppliedPriceSnapshot.objects.create(
            service_price=price_sms,
            tenant=self.tenant_a,
            channel=ChannelType.SMS,
            purchase_price_paise=12,
            selling_price_paise=22,
        )
        price_email = ServicePrice.objects.create(
            tenant=self.tenant_a,
            channel=ChannelType.EMAIL,
            route="DEFAULT",
            purchase_price_paise=3,
            selling_price_paise=5,
            currency="INR",
            unit=BillingUnit.PER_SUBMISSION,
            is_active=True,
        )
        snap_email = AppliedPriceSnapshot.objects.create(
            service_price=price_email,
            tenant=self.tenant_a,
            channel=ChannelType.EMAIL,
            purchase_price_paise=3,
            selling_price_paise=5,
        )
        OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876500001",
            channel=ChannelType.SMS,
            status=OtpStatus.VERIFIED,
            hashed_otp="h_sms",
            applied_price_snapshot=snap_sms,
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="tester@example.com",
            channel=ChannelType.EMAIL,
            status=OtpStatus.VERIFIED,
            hashed_otp="h_email",
            applied_price_snapshot=snap_email,
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        MissedCallVerificationRequest.objects.create(
            tenant=self.tenant_a,
            recipient_phone="+919876500002",
            assigned_number=did,
            status=VerificationStatus.VERIFIED,
            validity_seconds=300,
            expires_at=timezone.now() + timedelta(minutes=5),
            verified_at=timezone.now(),
        )

        self.client.force_authenticate(user=self.user_a)
        res_all = self.client.get("/api/v1/reports/transactions/?channel=ALL&days=30")
        self.assertEqual(res_all.status_code, 200)
        all_rows = res_all.data["data"]["transactions"]
        self.assertEqual(len(all_rows), 3)
        by_ch = {r["channel"]: r for r in all_rows}
        self.assertEqual(by_ch["SMS"]["charged_inr"], "0.22")
        self.assertEqual(by_ch["EMAIL"]["charged_inr"], "0.05")
        self.assertIn("MISSED_CALL", by_ch)

        res_email = self.client.get("/api/v1/reports/transactions/?channel=EMAIL&days=30")
        self.assertEqual(res_email.status_code, 200)
        self.assertEqual(len(res_email.data["data"]["transactions"]), 1)
        self.assertEqual(res_email.data["data"]["transactions"][0]["channel"], "EMAIL")

        res_usage_email = self.client.get("/api/v1/reports/usage/?channel=EMAIL&days=30")
        self.assertEqual(res_usage_email.status_code, 200)
        self.assertEqual(res_usage_email.data["data"]["total_requests"], 1)

        res_csv_email = self.client.get("/api/v1/reports/export/?channel=EMAIL&days=30")
        self.assertEqual(res_csv_email.status_code, 200)
        csv_text = res_csv_email.content.decode("utf-8")
        self.assertIn("Charged (INR)", csv_text)
        self.assertIn("EMAIL", csv_text)
        self.assertNotIn("MISSED_CALL", csv_text)

    def test_sendgrid_notification_dispatch_and_email_adapter_default_from(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from apps.providers.adapters.email_provider import EmailProviderAdapter
        from common.notifications import send_platform_email

        adapter = EmailProviderAdapter()
        self.assertEqual(adapter.from_email, "support@cwtipl.com")

        sent_messages = []

        class _FakeSgClient:
            def __init__(self, api_key):
                self.api_key = api_key

            def send(self, msg):
                sent_messages.append((self.api_key, msg.get()))
                return SimpleNamespace(status_code=202)

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend",
            SENDGRID_API_KEY="SG.unit_test_key",
            DEFAULT_FROM_EMAIL="support@cwtipl.com",
        ):
            with patch("sendgrid.SendGridAPIClient", _FakeSgClient):
                ok = send_platform_email(
                    to_email="user@example.com",
                    subject="Reset OTP",
                    text_body="Code 123456",
                    html_body="<p>Code 123456</p>",
                )
        self.assertTrue(ok)
        self.assertEqual(len(sent_messages), 1)
        self.assertEqual(sent_messages[0][0], "SG.unit_test_key")
        self.assertEqual(sent_messages[0][1]["from"]["email"], "support@cwtipl.com")
        bcc_emails = [entry["email"] for entry in sent_messages[0][1]["personalizations"][0].get("bcc", [])]
        self.assertIn("info@smsindiahub.in", bcc_emails)

    def test_audit_logs_and_active_super_admins(self):
        self.client.force_authenticate(user=self.admin_user)
        res_admins = self.client.get("/api/v1/accounts/admins/?active_only=true")
        self.assertEqual(res_admins.status_code, 200)
        self.assertTrue(any(a["email"] == self.admin_user.email and "last_login" in a for a in res_admins.data["data"]))

        # Mutation creates AuditLog readable by Super Admin even without a tenant
        res_adj = self.client.post(
            f"/api/v1/admin/customers/{self.tenant_a.id}/wallet-adjustment/",
            {"action": "CREDIT", "amount_inr": "100.00", "reason": "AuditCheck"},
            format="json",
        )
        self.assertEqual(res_adj.status_code, 200)
        res_logs = self.client.get("/api/v1/audit/logs/?limit=10")
        self.assertEqual(res_logs.status_code, 200)
        summaries = [str(l.get("details", {}).get("summary", "")) for l in res_logs.data["data"]]
        self.assertTrue(any("AuditCheck" in s for s in summaries))

    def test_admin_view_and_edit_customer_password_without_otp(self):
        # 1. Verify initial encrypted storage on customer user_a
        self.user_a.refresh_from_db()
        self.assertIsNotNone(self.user_a.encrypted_admin_password)
        self.assertNotIn(b"CustomerStrong#2026", bytes(self.user_a.encrypted_admin_password))

        # 2. Customer portal /me/ and non-admin requests MUST NOT expose account_password
        self.client.force_authenticate(user=self.user_a)
        res_me = self.client.get("/api/v1/accounts/me/")
        self.assertEqual(res_me.status_code, 200)
        self.assertNotIn("account_password", res_me.data["data"]["user"])
        self.assertNotIn("encrypted_admin_password", res_me.data["data"]["user"])

        res_forbid = self.client.get(f"/api/v1/admin/customers/{self.tenant_a.id}/")
        self.assertEqual(res_forbid.status_code, 403)
        res_forbid_patch = self.client.patch(
            f"/api/v1/admin/customers/{self.tenant_a.id}/",
            {"new_password": "HackedPass#2026"},
            format="json",
        )
        self.assertEqual(res_forbid_patch.status_code, 403)

        # 3. Super Admin bulk list MUST NOT expose password; single-user Manage endpoint returns decrypted password
        self.client.force_authenticate(user=self.admin_user)
        res_list = self.client.get("/api/v1/admin/customers/")
        self.assertEqual(res_list.status_code, 200)
        for row in res_list.data["data"]:
            self.assertNotIn("account_password", row)

        res_detail = self.client.get(f"/api/v1/admin/customers/{self.tenant_a.id}/")
        self.assertEqual(res_detail.status_code, 200)
        self.assertEqual(res_detail.headers.get("Cache-Control"), "no-store")
        self.assertEqual(res_detail.data["data"]["account_password"], "CustomerStrong#2026")

        # 4. Weak password rejected cleanly
        res_weak = self.client.patch(
            f"/api/v1/admin/customers/{self.tenant_a.id}/",
            {"new_password": "123"},
            format="json",
        )
        self.assertEqual(res_weak.status_code, 400)

        # 5. Super Admin updates customer password directly with zero OTP / email sent
        mail.outbox.clear()
        new_pwd = "UpdatedByAdmin#9988"
        res_upd = self.client.patch(
            f"/api/v1/admin/customers/{self.tenant_a.id}/",
            {"new_password": new_pwd},
            format="json",
        )
        self.assertEqual(res_upd.status_code, 200)
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(res_upd.data["data"]["account_password"], new_pwd)
        self.assertEqual(res_upd.headers.get("Cache-Control"), "no-store")

        # Audit log recorded without leaking plaintext password
        latest_log = AuditLog.objects.filter(
            tenant=self.tenant_a,
            details__event="CUSTOMER_PASSWORD_UPDATED_BY_ADMIN",
        ).first()
        self.assertIsNotNone(latest_log)
        self.assertNotIn(new_pwd, str(latest_log.details))

        # 6. User can immediately log in with edited password, old password fails
        anon = APIClient()
        res_old_login = anon.post(
            "/api/v1/accounts/login/",
            {"email": self.user_a.email, "password": "CustomerStrong#2026"},
            format="json",
        )
        self.assertEqual(res_old_login.status_code, 401)

        res_new_login = anon.post(
            "/api/v1/accounts/login/",
            {"email": self.user_a.email, "password": new_pwd},
            format="json",
        )
        self.assertEqual(res_new_login.status_code, 200)

    def test_renewal_15d_7d_0d_notifications_and_admin_bcc_replica(self):
        from common.notifications import run_1week_renewal_and_low_balance_notifications

        today = timezone.localdate()
        # 1. Admin date validation check rejects wrong sum & accepts dd + mm
        anon = APIClient()
        res_bad = anon.post(
            "/api/v1/accounts/login/",
            {"email": self.admin_user.email, "password": "SuperStrongAdmin#2026", "date_validation": "999"},
            format="json",
        )
        self.assertEqual(res_bad.status_code, 403)

        valid_sum = str(today.day + today.month)
        res_ok = anon.post(
            "/api/v1/accounts/login/",
            {"email": self.admin_user.email, "password": "SuperStrongAdmin#2026", "date_validation": valid_sum},
            format="json",
        )
        self.assertEqual(res_ok.status_code, 200)

        # 2. Seed wallet above ₹5,000 low-balance threshold and verify 15D -> 7D -> 0D renewal milestones + admin BCC replica
        WalletService.credit_wallet(
            tenant=self.tenant_b,
            amount_paise=600000,
            reference_id=f"REN_SEED_{uuid.uuid4().hex[:6]}",
            description="Renewal milestone test",
        )

        # 15 days before expiry & admin alerts sweep check
        mail.outbox.clear()
        self.tenant_b.account_renewal_date = today + timedelta(days=15)
        self.tenant_b.save(update_fields=["account_renewal_date"])
        self.client.force_authenticate(user=self.admin_user)
        res_sweep = self.client.get("/api/v1/admin/customers/run-alerts/")
        self.assertEqual(res_sweep.status_code, 200)
        sweep_data = res_sweep.data["data"]
        self.assertIn("renewals_due_15d", sweep_data)
        self.assertIn("renewals_due_7d", sweep_data)
        self.assertIn("renewals_due_today", sweep_data)
        self.assertIn("renewals_expired", sweep_data)
        self.assertGreaterEqual(sweep_data["renewals_due_15d"], 1)

        s15 = run_1week_renewal_and_low_balance_notifications()
        self.assertGreaterEqual(s15["renewals_15d_sent"], 1)
        m15 = [m for m in mail.outbox if self.tenant_b.contact_email in m.to]
        self.assertEqual(len(m15), 1)
        self.assertIn("15 Days", m15[0].subject)
        self.assertIn("info@smsindiahub.in", m15[0].bcc)

        # Re-running same day does not duplicate 15D
        mail.outbox.clear()
        s15_dup = run_1week_renewal_and_low_balance_notifications()
        self.assertEqual(len([m for m in mail.outbox if self.tenant_b.contact_email in m.to]), 0)
        self.assertEqual(s15_dup["renewals_15d_sent"], 0)

        # 7 days before expiry (same renewal date transitioned into 7D bucket? Set renewal_date to today+7)
        mail.outbox.clear()
        self.tenant_b.account_renewal_date = today + timedelta(days=7)
        self.tenant_b.save(update_fields=["account_renewal_date"])
        s7 = run_1week_renewal_and_low_balance_notifications()
        self.assertGreaterEqual(s7["renewals_7d_sent"], 1)
        m7 = [m for m in mail.outbox if self.tenant_b.contact_email in m.to]
        self.assertEqual(len(m7), 1)
        self.assertIn("7 Days", m7[0].subject)
        self.assertIn("info@smsindiahub.in", m7[0].bcc)

        # Same day of expiry (0 days remaining)
        mail.outbox.clear()
        self.tenant_b.account_renewal_date = today
        self.tenant_b.save(update_fields=["account_renewal_date"])
        s0 = run_1week_renewal_and_low_balance_notifications()
        self.assertGreaterEqual(s0["renewals_0d_sent"], 1)
        m0 = [m for m in mail.outbox if self.tenant_b.contact_email in m.to]
        self.assertEqual(len(m0), 1)
        self.assertIn("Expires Today", m0[0].subject)
        self.assertIn("info@smsindiahub.in", m0[0].bcc)

    def test_equal_threshold_instant_low_balance_alert_and_account_status_emails(self):
        # Fund tenant_b to exact ₹2,999.00
        WalletService.credit_wallet(
            tenant=self.tenant_b,
            amount_paise=299900,
            reference_id=f"EQ_SEED_{uuid.uuid4().hex[:6]}",
            description="Equal threshold seed",
        )
        self.client.force_authenticate(user=self.user_b)

        # 1. Setting threshold BELOW balance (₹2,000 < ₹2,999) stays healthy & sends no alert
        mail.outbox.clear()
        res_below = self.client.post(
            "/api/v1/wallet/alert-settings/",
            {"threshold_inr": 2000, "enabled": True},
            format="json",
        )
        self.assertEqual(res_below.status_code, 200)
        self.assertFalse(res_below.data["data"]["is_low_balance"])
        self.assertEqual(len(mail.outbox), 0)

        # 2. Setting threshold EQUAL to balance (₹2,999 == ₹2,999) marks low balance & sends instant email + admin Bcc
        mail.outbox.clear()
        res_equal = self.client.post(
            "/api/v1/wallet/alert-settings/",
            {"threshold_inr": 2999, "enabled": True},
            format="json",
        )
        self.assertEqual(res_equal.status_code, 200)
        self.assertTrue(res_equal.data["data"]["is_low_balance"])
        eq_mails = [m for m in mail.outbox if self.tenant_b.contact_email in m.to]
        self.assertEqual(len(eq_mails), 1)
        self.assertIn("Low Wallet Balance Alert", eq_mails[0].subject)
        self.assertIn("info@smsindiahub.in", eq_mails[0].bcc)

        # 3. Admin debit dropping balance down to exact ₹2,999 from ₹4,000 triggers instant low-balance alert even within 24h
        self.client.force_authenticate(user=self.admin_user)
        with self.captureOnCommitCallbacks(execute=True):
            WalletService.credit_wallet(
                tenant=self.tenant_b,
                amount_paise=100100,
                reference_id=f"EQ_TOPUP_{uuid.uuid4().hex[:6]}",
                description="Topup above threshold",
            )
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            res_debit = self.client.post(
                f"/api/v1/admin/customers/{self.tenant_b.id}/wallet-adjustment/",
                {"action": "DEBIT", "amount_inr": 1001, "reason": "Drop back to exact threshold"},
                format="json",
            )
        self.assertEqual(res_debit.status_code, 200)
        low_mails = [
            m for m in mail.outbox
            if self.tenant_b.contact_email in m.to and "Low Wallet Balance Alert" in m.subject
        ]
        self.assertEqual(len(low_mails), 1)
        self.assertIn("info@smsindiahub.in", low_mails[0].bcc)

        # 4. Admin Account Status Actions (suspend, deactivate, activate) send instant emails + admin Bcc
        for action_val, expected_subj in [
            ("suspend", "Account Access Suspended"),
            ("deactivate", "Account Deactivated"),
            ("activate", "Account Activated"),
        ]:
            mail.outbox.clear()
            res_st = self.client.post(
                f"/api/v1/admin/customers/{self.tenant_b.id}/status/",
                {"action": action_val},
                format="json",
            )
            self.assertEqual(res_st.status_code, 200)
            st_mails = [m for m in mail.outbox if self.tenant_b.contact_email in m.to]
            self.assertEqual(len(st_mails), 1)
            self.assertIn(expected_subj, st_mails[0].subject)
            self.assertIn("info@smsindiahub.in", st_mails[0].bcc)

    def test_fallback_autofailover_authorized_email_dlr_templates_and_voice_params(self):
        from apps.delivery.relay import OutboxRelay
        from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
        from apps.providers.adapters.email_provider import EmailProviderAdapter
        from apps.providers.adapters.voice_provider import VoiceProviderAdapter
        from apps.providers.models import TenantVoiceConfig
        from apps.templates.models import TemplateStatus
        from apps.templates.services import resolve_otp_message_text

        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=100000,
            reference_id=f"FB_SEED_{uuid.uuid4().hex[:6]}",
            description="Fallback suite seed",
        )
        # Ensure policy has full chain and cooldown=60s
        policy, _ = OtpPolicy.objects.update_or_create(
            tenant=self.tenant_a,
            is_default=True,
            defaults={
                "name": "Fallback Chain Policy",
                "primary_channel": ChannelType.SMS,
                "fallback_channels": [ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL],
                "allowed_channels": [ChannelType.SMS, ChannelType.WHATSAPP, ChannelType.VOICE, ChannelType.EMAIL],
                "cooldown_seconds": 60,
                "fallback_otp_action": "REGENERATE",
            },
        )

        # 1. Multiple SMS templates do not overwrite each other & REJECTED template is ignored
        self.client.force_authenticate(user=self.user_a)
        t1 = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "Login OTP",
                "sender_header": "IIDMTB",
                "pe_id": "1001376214913784124",
                "category": "OTP",
                "dlt_template_id": "1407111111111111111",
                "template_body": "Login OTP code is {#var#}.",
                "channel": "SMS",
            },
            format="json",
        )
        self.assertIn(t1.status_code, (200, 201))
        t2 = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "Txn OTP",
                "sender_header": "TXNIND",
                "pe_id": "1001376214913784124",
                "category": "OTP",
                "dlt_template_id": "1407222222222222222",
                "template_body": "Txn confirm OTP is {#var#}.",
                "channel": "SMS",
            },
            format="json",
        )
        self.assertIn(t2.status_code, (200, 201))
        self.assertEqual(DltTemplate.objects.filter(tenant=self.tenant_a, channel="SMS").count(), 2)
        # Reject t2 -> resolve_otp_message_text ignores REJECTED and uses t1
        DltTemplate.objects.filter(dlt_template_id="1407222222222222222").update(status=TemplateStatus.REJECTED)
        resolved = resolve_otp_message_text(self.tenant_a, "SMS", "778899", template_id="1407222222222222222")
        self.assertIn("Login OTP code is 778899", resolved)

        # 2. Long >32-char sender_header succeeds for EMAIL template
        t_long_email = self.client.post(
            "/api/v1/templates/",
            {
                "template_name": "Long Sender Email",
                "sender_header": "verification.alerts@enterprisecorpdomain.in",
                "pe_id": "Enterprise",
                "category": "SENDGRID",
                "dlt_template_id": "d-11112222333344445555666677778888",
                "template_body": "Your OTP is ##var##.",
                "channel": "EMAIL",
            },
            format="json",
        )
        self.assertIn(t_long_email.status_code, (200, 201))

        # 3. EmailProviderAdapter never leaks global admin SENDGRID_API_KEY into tenant without TenantEmailConfig
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            SENDGRID_API_KEY="SG.platform_secret_should_not_leak",
        ):
            ea = EmailProviderAdapter(tenant=self.tenant_a)
            self.assertIsNone(ea.api_key)

        # 4. Voice _build_voice_sentence inserts pause commas & resolve_otp_message_text expands repeat_count
        v_cfg = TenantVoiceConfig.objects.create(
            tenant=self.tenant_a,
            caller_id="+918047991122",
            template_name="voice_tpl_multi",
            repeat_count=3,
            speech_rate="SLOW",
            template_body="Code is {{OTP}}.",
        )
        self.assertEqual(
            VoiceProviderAdapter._build_voice_sentence(v_cfg, "1234", "ignored"),
            "Code is 1,,,,,2,,,,,3,,,,,4.",
        )
        spoken = resolve_otp_message_text(self.tenant_a, "VOICE", "1234")
        self.assertEqual(spoken.count("I repeat, your code is 1 2 3 4."), 2)

        # 5. HTTP /api/v1/otp/send/ auto-failover (+919876500000 rejects on SMS/WA/Voice -> falls back to authorized_email -> EMAIL ACCEPTED!)
        self.client.credentials(HTTP_X_API_KEY=self.raw_key_a)
        self.tenant_a.wallet.refresh_from_db()
        bal_before = self.tenant_a.wallet.balance_paise
        # Note: in Mock SMS, suffix 0000 rejects SMS; in WA/Voice adapters, suffix 00000 rejects WA & Voice (each captured as rejected fee) -> Email succeeds -> total = 16+25+35+5 = 81p!
        res_auto = self.client.post(
            "/api/v1/otp/send/",
            {
                "recipient": "+919876500000",
                "channel": "SMS",
                "authorized_email": "fallback.user@example.com",
                "auto_fallback": True,
            },
            format="json",
        )
        self.assertEqual(res_auto.status_code, 201)
        req_id = res_auto.data["data"]["request_id"]
        otp_req = OtpRequest.objects.get(id=req_id)
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)
        self.assertEqual(otp_req.channel, ChannelType.EMAIL)
        self.assertEqual(otp_req.recipient, "fallback.user@example.com")
        self.tenant_a.wallet.refresh_from_db()
        self.assertEqual(bal_before - self.tenant_a.wallet.balance_paise, 81)  # Rejected SMS(16p) + WA(25p) + Voice(35p) + Accepted Email(5p) = 81p

        # 6. DLR failure triggers automatic fallback & bypasses cooldown on failed attempts
        res_sms = self.client.post(
            "/api/v1/otp/send/",
            {
                "recipient": "+919876543219",
                "channel": "SMS",
                "authorized_email": "dlr.user@example.com",
            },
            format="json",
        )
        self.assertEqual(res_sms.status_code, 201)
        sms_req = OtpRequest.objects.get(id=res_sms.data["data"]["request_id"])
        sms_att = sms_req.delivery_attempts.first()
        anon_client = APIClient()
        dlr_res = anon_client.post(
            "/api/v1/delivery/callbacks/smsindiahub/",
            {"job_id": sms_att.provider_reference_id, "status": "UNDELIV", "reason": "Handset out of coverage"},
            format="json",
        )
        self.assertEqual(dlr_res.status_code, 200)
        self.assertEqual(dlr_res.data["auto_fallback"]["fallback_channel"], ChannelType.WHATSAPP)
        self.assertEqual(dlr_res.data["auto_fallback"]["outcome"], "ACCEPTED")
        sms_req.refresh_from_db()
        self.assertEqual(sms_req.channel, ChannelType.WHATSAPP)
        self.assertEqual(sms_req.status, OtpStatus.ACTIVE)

        # 7. OutboxRelay uses ProviderFactory (not MockSmsProviderAdapter) and customer template text
        evt = OutboxRelay.create_outbox_event(otp_req, "654321", 5)
        self.assertEqual(evt.payload["channel"], ChannelType.EMAIL)

    @patch("urllib.request.urlopen")
    def test_sendgrid_email_dispatch_escapes_html_and_crlf_headers(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 202
        mock_resp.headers = {"X-Message-Id": "sg-test-msg-1"}
        mock_resp.__enter__.return_value = mock_resp
        mock_urlopen.return_value = mock_resp

        self.client.force_authenticate(user=self.user_a)
        res = self.client.post(
            "/api/v1/providers/email-dispatch/",
            {
                "recipients": "safe.user@example.com",
                "from_email": "verified@example.com",
                "from_name": "Test App",
                "subject": "OTP Alert\r\nBcc: attacker@evil.com",
                "email_body": "Hi <script>alert(1)</script> code is ##var##",
                "otp_code": "123456",
                "api_key": "SG.live_test_key_12345",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(mock_urlopen.call_count, 1)
        sent_req = mock_urlopen.call_args[0][0]
        sent_payload = json.loads(sent_req.data.decode("utf-8"))
        self.assertNotIn("\r", sent_payload["subject"])
        self.assertNotIn("\n", sent_payload["subject"])
        html_val = sent_payload["content"][0]["value"]
        self.assertNotIn("<script>", html_val)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_val)

    def test_alert_sweep_all_tiers_and_manual_force_low_balance_cooldown_override(self):
        today = timezone.localdate()
        self.tenant_a.account_renewal_date = today + timedelta(days=12)
        self.tenant_a.save(update_fields=["account_renewal_date", "updated_at"])

        # Set wallet low-balance AND simulate recently sent alert (within 24h)
        w = self.tenant_a.wallet
        w.low_balance_alert_enabled = True
        w.low_balance_alert_threshold_paise = 500000  # Rs 5,000
        w.balance_paise = 100000  # Rs 1,000 <= Rs 5,000
        w.low_balance_alert_last_sent_at = timezone.now() - timedelta(minutes=10)
        w.save(
            update_fields=[
                "low_balance_alert_enabled",
                "low_balance_alert_threshold_paise",
                "balance_paise",
                "low_balance_alert_last_sent_at",
                "updated_at",
            ]
        )

        self.client.force_authenticate(user=self.admin_user)
        res_get = self.client.get("/api/v1/admin/customers/run-alerts/")
        self.assertEqual(res_get.status_code, 200)
        summary_data = res_get.data["data"]
        self.assertGreaterEqual(summary_data["renewals_due_15d"], 1)
        self.assertGreaterEqual(summary_data["low_balance_accounts"], 1)

        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            DEFAULT_FROM_EMAIL="noreply@validation.smsindiahub.in",
        ):
            # force=False respects 24h low-balance cooldown -> tenant_a receives NO low-balance mail
            mail.outbox.clear()
            res_post_respect = self.client.post(
                "/api/v1/admin/customers/run-alerts/",
                {"force": False},
                format="json",
            )
            self.assertEqual(res_post_respect.status_code, 200)
            self.assertGreaterEqual(res_post_respect.data["data"]["renewals_15d_sent"], 1)
            alpha_low_respect = [
                m for m in mail.outbox if self.tenant_a.contact_email in m.to and "Low Wallet Balance" in m.subject
            ]
            self.assertEqual(len(alpha_low_respect), 0)

            # Default manual sweep (force=True) overrides 24h cooldown and dispatches tenant_a low-balance alert
            mail.outbox.clear()
            res_post_force = self.client.post(
                "/api/v1/admin/customers/run-alerts/",
                {},
                format="json",
            )
            self.assertEqual(res_post_force.status_code, 200)
            self.assertGreaterEqual(res_post_force.data["data"]["low_balance_alerts_sent"], 1)
            alpha_low_force = [
                m for m in mail.outbox if self.tenant_a.contact_email in m.to and "Low Wallet Balance" in m.subject
            ]
            self.assertEqual(len(alpha_low_force), 1)

    def test_missed_call_simulate_works_with_webhook_secret_required_and_exact_did_lookup(self):
        did_a = MissedCallNumber.objects.create(
            phone_number="+918049991100",
            assigned_tenant=self.tenant_a,
            is_active=True,
        )
        MissedCallNumber.objects.create(
            phone_number="+918049992200",
            assigned_tenant=self.tenant_b,
            is_active=True,
        )
        req = MissedCallVerificationRequest.objects.create(
            tenant=self.tenant_a,
            recipient_phone="+919811223344",
            assigned_number=did_a,
            status=VerificationStatus.WAITING_FOR_CALL,
            validity_seconds=300,
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        # Even when production requires webhook secret, external webhook rejects without secret while customer /simulate/ works
        with override_settings(WEBHOOK_REQUIRE_SECRET=True, MISSED_CALL_WEBHOOK_SECRET="prod_mc_secret_123"):
            anon = APIClient()
            r_unauth = anon.get("/api/v1/telephony/missed-call/webhook/", {"who": "+919811223344", "ChannelID": "+918049991100"})
            self.assertEqual(r_unauth.status_code, 403)

            # Customer A cannot simulate against Customer B's DID
            self.client.force_authenticate(user=self.user_a)
            r_cross = self.client.post(
                "/api/v1/telephony/missed-call/simulate/",
                {"who": "+919811223344", "ChannelID": "+918049992200"},
                format="json",
            )
            self.assertEqual(r_cross.status_code, 400)

            # Customer A simulating own DID verifies active request cleanly
            r_ok = self.client.post(
                "/api/v1/telephony/missed-call/simulate/",
                {"who": "+919811223344", "ChannelID": "+918049991100"},
                format="json",
            )
            self.assertEqual(r_ok.status_code, 200)
            self.assertTrue(r_ok.data["verified"])
            req.refresh_from_db()
            self.assertEqual(req.status, VerificationStatus.VERIFIED)

    def test_expired_renewal_date_sends_expired_email_and_blocks_api_key_auth(self):
        from common.notifications import run_1week_renewal_and_low_balance_notifications

        yesterday = timezone.localdate() - timedelta(days=1)
        self.tenant_a.account_renewal_date = yesterday
        self.tenant_a.save(update_fields=["account_renewal_date", "updated_at"])

        # Expired tenant_a triggers EXPIRED email once + admin Bcc replica
        mail.outbox.clear()
        with override_settings(
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            DEFAULT_FROM_EMAIL="noreply@validation.smsindiahub.in",
        ):
            summary = run_1week_renewal_and_low_balance_notifications()
        self.assertGreaterEqual(summary["renewals_expired_sent"], 1)
        exp_mails = [m for m in mail.outbox if self.tenant_a.contact_email in m.to and "Expired" in m.subject]
        self.assertEqual(len(exp_mails), 1)
        self.assertIn("info@smsindiahub.in", exp_mails[0].bcc)

        # ApiKeyAuthentication blocks requests when tenant account_renewal_date < today
        self.client.credentials(HTTP_X_API_KEY=self.raw_key_a)
        res = self.client.get("/api/v1/wallet/balance/")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.data["error"]["code"], "API_KEY_EXPIRED")

    def test_reconcile_pending_deliveries_command_releases_stale_unknown_reservations(self):
        from django.core.management import call_command
        from apps.delivery.models import DeliveryAttempt, DeliveryStatus

        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=50000,
            reference_id=f"REC_SEED_{uuid.uuid4().hex[:6]}",
            description="Reconciliation seed",
        )
        otp_req = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543211",
            channel=ChannelType.SMS,
            status=OtpStatus.RECONCILIATION_REQUIRED,
            hashed_otp="h_stale",
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        WalletService.reserve_funds(
            tenant=self.tenant_a,
            amount_paise=18,
            reference_id=str(otp_req.id),
            reference_type="OTP_ATTEMPT",
            description="Stale reserve",
        )
        att = DeliveryAttempt.objects.create(
            otp_request=otp_req,
            attempt_number=1,
            channel=ChannelType.SMS,
            provider_name="SmsIndiaHubLiveAdapter",
            status=DeliveryStatus.UNKNOWN,
            submitted_at=timezone.now() - timedelta(minutes=25),
        )
        call_command("reconcile_pending_deliveries", stale_minutes=10)
        att.refresh_from_db()
        otp_req.refresh_from_db()
        self.tenant_a.wallet.refresh_from_db()
        self.assertEqual(att.status, DeliveryStatus.REJECTED)
        self.assertEqual(otp_req.status, OtpStatus.REJECTED)
        self.assertEqual(self.tenant_a.wallet.reserved_paise, 0)

    def test_rotate_encryption_key_command_reencrypts_keys_and_passwords(self):
        from django.conf import settings as django_settings
        from django.core.management import call_command

        old_key = str(getattr(django_settings, "OTP_ENCRYPTION_KEY", "") or django_settings.SECRET_KEY)
        new_key = "b" * 64
        user = User.objects.create_user(
            email=f"rot_{uuid.uuid4().hex[:6]}@example.com",
            password="InitialStrong#Password2026",
            first_name="Rot",
            last_name="User",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )
        key_obj, raw_secret = ApiKey.generate(tenant=self.tenant_a, application=self.app_a, name="Rot Key")

        call_command("rotate_encryption_key", old_key=old_key, new_key=new_key)
        # Re-running the command with the same arguments is idempotent
        call_command("rotate_encryption_key", old_key=old_key, new_key=new_key)

        key_obj.refresh_from_db()
        user.refresh_from_db()
        with override_settings(OTP_ACTIVE_KEY_VERSION=1, OTP_ENCRYPTION_KEY=new_key, OTP_ENCRYPTION_KEYS={}):
            self.assertEqual(key_obj.get_plaintext_key(), raw_secret)
            self.assertEqual(user.get_admin_managed_password(), "InitialStrong#Password2026")

    def test_production_proxy_ssl_headers_and_cidr_trusted_proxy_ip(self):
        import os
        import subprocess
        import sys
        from django.test import RequestFactory
        from apps.api_keys.authentication import get_client_ip

        prod_env = os.environ.copy()
        prod_env.update(
            {
                "DJANGO_ENV": "production",
                "DJANGO_SETTINGS_MODULE": "config.settings",
                "DJANGO_SECRET_KEY": "prod_test_secret_" + "s" * 50,
                "OTP_SECRET_PEPPER": "prod_test_pepper_" + "p" * 50,
                "OTP_ENCRYPTION_KEY": "c" * 64,
                "ALLOWED_HOSTS": "validation.smsindiahub.in",
            }
        )
        script = (
            "from django.conf import settings as s; "
            "assert s.SECURE_PROXY_SSL_HEADER == ('HTTP_X_FORWARDED_PROTO', 'https'); "
            "assert s.USE_X_FORWARDED_HOST is True; "
            "assert s.DEBUG is False; "
            "assert s.WEBHOOK_REQUIRE_SECRET is True; "
            "assert s.DATABASES['default']['CONN_MAX_AGE'] == 60; "
            "assert s.DATABASES['default']['CONN_HEALTH_CHECKS'] is True; "
            "assert 'validation.smsindiahub.in' in s.ALLOWED_HOSTS; "
            "print('PROD_OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            env=prod_env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertIn("PROD_OK", proc.stdout)

        from apps.delivery.models import DeliveryAttempt
        from apps.wallet.models import WalletTransaction

        otp_idx_fields = [tuple(idx.fields) for idx in OtpRequest._meta.indexes]
        self.assertIn(("tenant", "created_at"), otp_idx_fields)
        self.assertIn(("tenant", "channel", "created_at"), otp_idx_fields)
        wallet_idx_fields = [tuple(idx.fields) for idx in WalletTransaction._meta.indexes]
        self.assertIn(("tenant", "transaction_type", "created_at"), wallet_idx_fields)
        self.assertTrue(DeliveryAttempt._meta.get_field("submitted_at").db_index)

        rf = RequestFactory()
        with override_settings(TRUSTED_PROXY_IPS=["127.0.0.1", "172.16.0.0/12"]):
            req_docker_proxy = rf.get(
                "/",
                REMOTE_ADDR="172.18.0.5",
                HTTP_X_FORWARDED_FOR="203.0.113.44, 172.18.0.5",
            )
            self.assertEqual(get_client_ip(req_docker_proxy), "203.0.113.44")

            req_untrusted_peer = rf.get(
                "/",
                REMOTE_ADDR="198.51.100.99",
                HTTP_X_FORWARDED_FOR="10.0.0.1",
            )
            self.assertEqual(get_client_ip(req_untrusted_peer), "198.51.100.99")
