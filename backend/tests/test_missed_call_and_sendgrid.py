import uuid
from datetime import timedelta
import pytest
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.providers.adapters.email_provider import EmailProviderAdapter
from apps.providers.models import TenantEmailConfig
from apps.telephony.models import (
    InboundCallEvent,
    MissedCallNumber,
    MissedCallVerificationRequest,
    VerificationStatus,
)
from apps.tenants.models import Tenant, TenantType


@pytest.mark.django_db(transaction=True)
class TestMissedCallAndSendGrid(TransactionTestCase):
    """
    Comprehensive test suite for:
    1. Tenant-specific SendGrid Email OTP configuration and adapter dispatch.
    2. Missed Call Verification end-to-end lifecycle:
       - Customer assigned number retrieval and tenant isolation.
       - Verification request creation.
       - Inbound provider call webhook ingestion and caller verification.
       - Duplicate webhook replay protection.
       - Unmatched / expired call handling.
       - Admin number inventory management and customer assignment.
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:8]

        # 1. Platform Super Admin (Root Admin)
        self.admin = User.objects.create_superuser(
            email=f"admin_{suffix}@smsindiahub.in",
            password="RootAdminPassword2026!",
            first_name="Root",
            last_name="Admin",
            is_root_admin=True,
        )

        # 2. Customer Tenant A and User A
        self.tenant_a = Tenant.objects.create(
            name=f"Enterprise Alpha {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.customer_a = User.objects.create_user(
            email=f"dev_a_{suffix}@alpha.in",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_a,
        )

        # 3. Customer Tenant B and User B
        self.tenant_b = Tenant.objects.create(
            name=f"Enterprise Beta {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.customer_b = User.objects.create_user(
            email=f"dev_b_{suffix}@beta.in",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant_b,
        )

        # 4. Assigned Missed Call Numbers
        self.number_a = MissedCallNumber.objects.create(
            phone_number=f"+91804700{suffix[:4]}",
            provider_name="SMSINDIAHUB",
            assigned_tenant=self.tenant_a,
            is_active=True,
            assignment_notes="Tenant A Dedicated Number",
        )
        self.number_b = MissedCallNumber.objects.create(
            phone_number=f"+91804799{suffix[:4]}",
            provider_name="SMSINDIAHUB",
            assigned_tenant=self.tenant_b,
            is_active=True,
            assignment_notes="Tenant B Dedicated Number",
        )

    # -------------------------------------------------------------------------
    # PART 1: SendGrid Tenant Email Configuration & Adapter
    # -------------------------------------------------------------------------
    def test_tenant_sendgrid_config_api_and_masking(self):
        """Verifies GET and POST /api/v1/providers/email-config/."""
        self.client.force_authenticate(user=self.customer_a)

        # GET creates default config
        get_res = self.client.get("/api/v1/providers/email-config/")
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.data["status"], "success")

        # POST updates SendGrid credentials
        payload = {
            "api_key": "SG_MOCK_SECRET_KEY_1234567890",
            "from_email": "auth@mycompany.com",
            "from_name": "MyCompany Verification",
            "contact_number": "+919109992291",
        }
        post_res = self.client.post("/api/v1/providers/email-config/", payload, format="json")
        self.assertEqual(post_res.status_code, 200)
        self.assertEqual(post_res.data["data"]["from_email"], "auth@mycompany.com")
        self.assertEqual(post_res.data["data"]["from_name"], "MyCompany Verification")
        self.assertIn("...", post_res.data["data"]["masked_key"])

        # Verify DB record
        cfg = TenantEmailConfig.objects.get(tenant=self.tenant_a)
        self.assertEqual(cfg.from_email, "auth@mycompany.com")
        self.assertEqual(cfg.api_key, "SG_MOCK_SECRET_KEY_1234567890")

    def test_sendgrid_adapter_dispatch_with_tenant_config(self):
        """Verifies EmailProviderAdapter dispatches through SendGrid using tenant config."""
        TenantEmailConfig.objects.create(
            tenant=self.tenant_a,
            api_key="SG_MOCK_TEST_KEY_ABCDEF123456",
            from_email="noreply@enterprisecorp.in",
            from_name="Enterprise Corp Auth",
        )

        adapter = EmailProviderAdapter(tenant=self.tenant_a)
        result = adapter.submit_message(
            recipient="user@example.com",
            message_text="Your OTP login code is 584920.",
            correlation_id="corr-sendgrid-01",
        )

        self.assertEqual(result.outcome.value, "ACCEPTED")
        self.assertTrue(result.provider_reference_id.startswith("SG-"))
        self.assertEqual(result.raw_response_redacted.get("gateway"), "SENDGRID_MOCK_API_V3")
        self.assertEqual(result.raw_response_redacted.get("from_email"), "noreply@enterprisecorp.in")

    # -------------------------------------------------------------------------
    # PART 2: Missed Call Verification Workflow
    # -------------------------------------------------------------------------
    def test_customer_assigned_number_isolation(self):
        """Verifies that Customer A sees only Number A and Customer B sees only Number B."""
        self.client.force_authenticate(user=self.customer_a)
        res_a = self.client.get("/api/v1/telephony/missed-call/assigned-number/")
        self.assertEqual(res_a.status_code, 200)
        self.assertEqual(res_a.data["data"]["phone_number"], self.number_a.phone_number)

        self.client.force_authenticate(user=self.customer_b)
        res_b = self.client.get("/api/v1/telephony/missed-call/assigned-number/")
        self.assertEqual(res_b.status_code, 200)
        self.assertEqual(res_b.data["data"]["phone_number"], self.number_b.phone_number)
        self.assertNotEqual(res_a.data["data"]["phone_number"], res_b.data["data"]["phone_number"])

    def test_missed_call_request_initiation(self):
        """Verifies creating a verification request via API."""
        self.client.force_authenticate(user=self.customer_a)
        payload = {
            "recipient_phone": "+919876543210",
            "customer_reference_id": "USER-REF-9901",
            "validity_seconds": 300,
        }
        res = self.client.post("/api/v1/telephony/missed-call/requests/", payload, format="json")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["status"], "success")
        self.assertEqual(res.data["data"]["recipient_phone"], "+919876543210")
        self.assertEqual(res.data["data"]["called_number"], self.number_a.phone_number)
        self.assertEqual(res.data["data"]["simple_status"], "Waiting for call")

    def test_inbound_call_webhook_verification_success(self):
        """
        Tests end-to-end inbound call verification:
        1. Customer A initiates request for +919876543210.
        2. Carrier webhook delivers inbound call from +919876543210 to Number A.
        3. Platform verifies the request and updates database records.
        """
        # Step 1: Customer creates verification request
        now = timezone.now()
        req = MissedCallVerificationRequest.objects.create(
            tenant=self.tenant_a,
            recipient_phone="+919876543210",
            customer_reference_id="ORDER-LOGIN-44",
            assigned_number=self.number_a,
            status=VerificationStatus.WAITING_FOR_CALL,
            validity_seconds=300,
            expires_at=now + timedelta(seconds=300),
        )

        # Step 2: Telephony carrier delivers webhook event
        webhook_payload = {
            "called_number": self.number_a.phone_number,
            "caller_number": "+919876543210",
            "provider_call_id": f"CALL-ID-{uuid.uuid4().hex[:10]}",
            "call_status": "MISSED",
            "call_duration": 4,
            "provider_name": "SMSINDIAHUB",
        }

        webhook_res = self.client.post(
            "/api/v1/telephony/missed-call/webhook/", webhook_payload, format="json"
        )
        self.assertEqual(webhook_res.status_code, 200)
        self.assertTrue(webhook_res.data["verified"])
        self.assertEqual(webhook_res.data["verification_request_id"], str(req.id))

        # Step 3: Verify DB state
        req.refresh_from_db()
        self.assertEqual(req.status, VerificationStatus.VERIFIED)
        self.assertEqual(req.simple_status_label, "Verified")
        self.assertIsNotNone(req.verified_at)
        self.assertEqual(req.caller_number, "+919876543210")

        # Step 4: Verify InboundCallEvent audit record
        event = InboundCallEvent.objects.get(provider_call_id=webhook_payload["provider_call_id"])
        self.assertTrue(event.is_processed)
        self.assertEqual(event.verification_request_id, req.id)

    def test_inbound_call_replay_protection(self):
        """Verifies that duplicate provider call webhooks are rejected safely without double-processing."""
        call_id = f"DUPLICATE-CALL-{uuid.uuid4().hex[:8]}"
        payload = {
            "called_number": self.number_a.phone_number,
            "caller_number": "+919999888877",
            "provider_call_id": call_id,
            "call_status": "MISSED",
        }

        # First delivery
        res1 = self.client.post("/api/v1/telephony/missed-call/webhook/", payload, format="json")
        self.assertEqual(res1.status_code, 200)

        # Second delivery (replay)
        res2 = self.client.post("/api/v1/telephony/missed-call/webhook/", payload, format="json")
        self.assertEqual(res2.status_code, 200)
        self.assertIn("Duplicate", res2.data["message"])

    def test_expired_request_does_not_verify_and_direct_call_auto_verifies(self):
        """
        Verifies that an expired API request itself is NOT mutated to VERIFIED,
        while the inbound call is still auto-verified as a new lead (zero leads missed).
        """
        past_time = timezone.now() - timedelta(minutes=10)
        req = MissedCallVerificationRequest.objects.create(
            tenant=self.tenant_a,
            recipient_phone="+919123456789",
            assigned_number=self.number_a,
            status=VerificationStatus.WAITING_FOR_CALL,
            validity_seconds=300,
            expires_at=past_time,
        )

        call_uuid = f"LATE-CALL-{uuid.uuid4().hex[:8]}"
        webhook_payload = {
            "called_number": self.number_a.phone_number,
            "caller_number": "+919123456789",
            "provider_call_id": call_uuid,
        }
        res = self.client.post("/api/v1/telephony/missed-call/webhook/", webhook_payload, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["verified"])
        self.assertNotEqual(res.data["verification_request_id"], str(req.id))

        req.refresh_from_db()
        self.assertNotEqual(req.status, VerificationStatus.VERIFIED)
        event = InboundCallEvent.objects.get(provider_call_id=call_uuid)
        self.assertIsNotNone(event.verification_request_id)
        self.assertEqual(event.verification_request.status, VerificationStatus.VERIFIED)

    def test_direct_inbound_call_verifies_and_deducts_wallet_when_priced(self):
        """
        Verifies that each direct inbound missed call marks VERIFIED in records,
        deducts MISSED_CALL price when wallet has funds, and never drops leads if balance is zero.
        """
        from apps.pricing.models import ChannelType, ServicePrice
        from apps.wallet.models import TransactionType, WalletTransaction
        from apps.wallet.services import WalletService

        ServicePrice.objects.create(
            tenant=self.tenant_a,
            channel=ChannelType.MISSED_CALL,
            route="DEFAULT",
            purchase_price_paise=10,
            selling_price_paise=25,
            is_active=True,
        )
        WalletService.credit_wallet(
            tenant=self.tenant_a,
            amount_paise=100,
            reference_id=f"mc-topup-{uuid.uuid4().hex[:6]}",
            reference_type="ADMIN_TOPUP",
            description="Missed call test balance",
        )

        # Call 1: deducts 25p and marks VERIFIED
        res1 = self.client.post(
            "/api/v1/telephony/missed-call/webhook/",
            {
                "called_number": self.number_a.phone_number,
                "caller_number": "+919893085852",
                "provider_call_id": f"DIRECT-MC-1-{uuid.uuid4().hex[:6]}",
            },
            format="json",
        )
        self.assertEqual(res1.status_code, 200)
        self.assertTrue(res1.data["verified"])
        self.assertEqual(res1.data["charged_paise"], 25)

        self.tenant_a.wallet.refresh_from_db()
        self.assertEqual(self.tenant_a.wallet.balance_paise, 75)
        self.assertEqual(
            WalletTransaction.objects.filter(
                tenant=self.tenant_a,
                transaction_type=TransactionType.CAPTURE,
                reference_type="MISSED_CALL_VERIFICATION",
            ).count(),
            1,
        )

        # Call on Tenant B with zero balance: lead STILL saves as VERIFIED (not dropped)
        res_b = self.client.post(
            "/api/v1/telephony/missed-call/webhook/",
            {
                "called_number": self.number_b.phone_number,
                "caller_number": "+919109992291",
                "provider_call_id": f"DIRECT-MC-ZERO-{uuid.uuid4().hex[:6]}",
            },
            format="json",
        )
        self.assertEqual(res_b.status_code, 200)
        self.assertTrue(res_b.data["verified"])
        self.assertEqual(res_b.data["charged_paise"], 0)

        self.client.force_authenticate(user=self.customer_a)
        rec_a = self.client.get("/api/v1/telephony/missed-call/records/")
        self.assertEqual(rec_a.status_code, 200)
        self.assertTrue(all(ev["verified"] for ev in rec_a.data["data"]["inbound_events"]))

    # -------------------------------------------------------------------------
    # PART 3: Admin Telephony Number Management
    # -------------------------------------------------------------------------
    def test_admin_number_inventory_and_assignment(self):
        """Verifies Admin number management: list, register, assign to customer."""
        self.client.force_authenticate(user=self.admin)

        # 1. Admin lists all numbers
        list_res = self.client.get(
            "/api/v1/admin/telephony/numbers/", HTTP_X_ADMIN_ACTION="admin-dashboard"
        )
        self.assertEqual(list_res.status_code, 200)
        self.assertGreaterEqual(list_res.data["total_count"], 2)

        # 2. Admin registers a new number
        new_phone = f"+91809911{uuid.uuid4().hex[:4]}"
        reg_payload = {
            "phone_number": new_phone,
            "provider_name": "SMSINDIAHUB",
            "is_active": True,
        }
        reg_res = self.client.post(
            "/api/v1/admin/telephony/numbers/",
            reg_payload,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(reg_res.status_code, 201)
        created_id = reg_res.data["data"]["id"]

        # 3. Admin assigns new number to Tenant A (reassigning from number A)
        assign_payload = {"tenant_id": str(self.tenant_a.id)}
        assign_res = self.client.post(
            f"/api/v1/admin/telephony/numbers/{created_id}/assign/",
            assign_payload,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(assign_res.status_code, 200)

        # Verify Tenant A now has new_phone assigned
        num_obj = MissedCallNumber.objects.get(id=created_id)
        self.assertEqual(num_obj.assigned_tenant_id, self.tenant_a.id)

    def test_non_admin_blocked_from_admin_telephony(self):
        """Verifies customer user cannot access admin telephony numbers API."""
        self.client.force_authenticate(user=self.customer_a)
        res = self.client.get("/api/v1/admin/telephony/numbers/")
        self.assertEqual(res.status_code, 403)
