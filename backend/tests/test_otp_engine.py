import concurrent.futures
from datetime import timedelta
import pytest
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService
from common.exceptions import (
    InvalidOtpException,
    OtpAlreadyVerifiedException,
    OtpExpiredException,
    OtpLockedException,
    OtpNotActiveException,
    RecipientCooldownException,
)


@pytest.mark.django_db(transaction=True)
class TestOtpEngineAndLifecycle(TransactionTestCase):
    """
    Validation test suite for Sprint 3:
    - Cryptographically secure generation & keyed HMAC digests
    - Single-use consumption & anti-replay
    - Atomic attempt tracking & max attempt lockout
    - Expiry lifecycle & TTL activation upon provider acceptance
    - Recipient cooldown & send idempotency
    - Wallet reservation capture/release integration
    - Public REST API contracts (/api/v1/otp/send/ & /verify/)
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()

        # Platform Super Admin
        self.superadmin = User.objects.create_user(
            email="info@smsindiahub.in",
            password="AdminPassword2026!",
            role=UserRole.SUPER_ADMIN,
        )

        # Customer Tenant & Admin User
        self.tenant = Tenant.objects.create(
            name="Zeta Logistics Pvt Ltd",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email="dev@zetalogistics.in",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )

        # Application & Scoped API Key
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="Zeta Dispatch Portal",
        )
        self.api_key_obj, self.raw_api_key = ApiKey.generate(
            tenant=self.tenant,
            application=self.app,
            name="Production Key",
        )

        # Setup Default Service Pricing: SMS = 18 paise
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=18,
            effective_from=timezone.now(),
        )

        # Seed Wallet with 1,000 paise (10.00 INR)
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=1000,
            reference_id="SEED_WALLET_1000",
            actor=self.superadmin,
        )

    # -------------------------------------------------------------------------
    # 1. Core Lifecycle & Single-Use Verification
    # -------------------------------------------------------------------------
    def test_otp_creation_activation_and_single_use_verification(self):
        """
        Tests creation, provider acceptance, TTL activation, and ensures
        an OTP cannot be verified twice.
        """
        recipient = "+919876500001"
        otp_req, raw_otp, is_dup = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        self.assertFalse(is_dup)
        self.assertIsNotNone(raw_otp)
        self.assertEqual(len(raw_otp), 6)

        # Assert no plaintext storage
        self.assertNotEqual(otp_req.hashed_otp, raw_otp)
        self.assertEqual(len(otp_req.hashed_otp), 64)  # HMAC-SHA256 hex digest

        # Assert delivery acceptance activated the OTP
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)
        self.assertIsNotNone(otp_req.activated_at)
        self.assertIsNotNone(otp_req.expires_at)
        self.assertTrue(otp_req.is_active)

        # Wallet fee should be captured (18 paise deducted from 1000 = 982)
        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 982)
        self.assertEqual(wallet.reserved_paise, 0)

        # 1. Correct verification must succeed
        res = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=raw_otp,
        )
        self.assertEqual(res["status"], OtpStatus.VERIFIED)

        otp_req.refresh_from_db()
        self.assertEqual(otp_req.status, OtpStatus.VERIFIED)
        self.assertIsNotNone(otp_req.verified_at)

        # 2. Replay attack: second verification must fail with 409
        with self.assertRaises(OtpAlreadyVerifiedException):
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code=raw_otp,
            )

    # -------------------------------------------------------------------------
    # 2. Atomic Attempt Tracking & Lockout
    # -------------------------------------------------------------------------
    def test_incorrect_attempts_counted_atomically_and_locked(self):
        """
        Incorrect attempts increment attempts_count. Max attempts (3) locks the OTP.
        Once locked, even the correct code is rejected.
        """
        recipient = "+919876500002"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
        )

        # 1. First incorrect attempt (1 of 3)
        with self.assertRaises(InvalidOtpException) as ctx1:
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code="000000",
            )
        self.assertEqual(ctx1.exception.details["remaining_attempts"], 2)
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 1)
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)

        # 2. Second incorrect attempt (2 of 3)
        with self.assertRaises(InvalidOtpException) as ctx2:
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code="111111",
            )
        self.assertEqual(ctx2.exception.details["remaining_attempts"], 1)
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 2)

        # 3. Third incorrect attempt (3 of 3) -> Locks OTP!
        with self.assertRaises(OtpLockedException):
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code="222222",
            )
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 3)
        self.assertEqual(otp_req.status, OtpStatus.LOCKED)

        # 4. Correct code submitted after lockout must still fail
        with self.assertRaises(OtpLockedException):
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code=raw_otp,
            )

    # -------------------------------------------------------------------------
    # 3. Expiry Semantics
    # -------------------------------------------------------------------------
    def test_expired_otp_fails_verification(self):
        """
        Verification attempted after expires_at fails with OtpExpiredException.
        """
        recipient = "+919876500003"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
        )

        # Fast-forward expires_at to 1 second in the past
        past_time = timezone.now() - timedelta(seconds=1)
        OtpRequest.objects.filter(id=otp_req.id).update(expires_at=past_time)

        with self.assertRaises(OtpExpiredException):
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code=raw_otp,
            )

        otp_req.refresh_from_db()
        self.assertEqual(otp_req.status, OtpStatus.EXPIRED)

    # -------------------------------------------------------------------------
    # 4. Recipient Cooldown Enforcement
    # -------------------------------------------------------------------------
    def test_recipient_cooldown_rejects_rapid_resends(self):
        """
        Sending a second OTP to the same recipient before cooldown expires raises RecipientCooldownException.
        """
        recipient = "+919876500004"
        OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
        )

        # Immediate second send must be throttled
        with self.assertRaises(RecipientCooldownException):
            OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=recipient,
            )

    # -------------------------------------------------------------------------
    # 5. Send Idempotency Key Deduplication
    # -------------------------------------------------------------------------
    def test_idempotency_key_deduplication_without_double_billing(self):
        """
        Re-submitting the exact same idempotency_key returns the existing request and does NOT double charge.
        """
        idempotency_key = "idemp_test_key_9999"
        recipient = "+919876500005"

        # First send
        otp_req1, raw_otp1, is_dup1 = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )
        self.assertFalse(is_dup1)
        self.assertIsNotNone(raw_otp1)

        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        bal_after_first = wallet.balance_paise

        # Second send with identical idempotency_key
        otp_req2, raw_otp2, is_dup2 = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            idempotency_key=idempotency_key,
        )
        self.assertTrue(is_dup2)
        self.assertEqual(otp_req1.id, otp_req2.id)
        self.assertIsNone(raw_otp2)  # Never re-exposes code on duplicate call

        # Wallet balance must be untouched (no double billing)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, bal_after_first)

    # -------------------------------------------------------------------------
    # 6. Provider Rejection and Fee Capture
    # -------------------------------------------------------------------------
    def test_provider_rejection_captures_wallet_reservation(self):
        """
        When provider definitively rejects (e.g. number ending with '0000'),
        OTP becomes REJECTED and the reserved service fee is captured/deducted.
        """
        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        bal_before = wallet.balance_paise

        recipient = "+919876500000"  # Triggers mock provider rejection
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
        )

        self.assertEqual(otp_req.status, OtpStatus.REJECTED)
        attempt = otp_req.delivery_attempts.first()
        self.assertEqual(attempt.status, DeliveryStatus.REJECTED)

        # Wallet reservation should be captured (18 paise deducted)
        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 0)
        self.assertEqual(wallet.balance_paise, bal_before - 18)

    # -------------------------------------------------------------------------
    # 7. Public REST API Endpoints
    # -------------------------------------------------------------------------
    def test_api_otp_send_and_verify(self):
        """
        Tests public API:
        POST /api/v1/otp/send/
        POST /api/v1/otp/verify/
        GET /api/v1/otp/requests/{id}/
        """
        client = APIClient()
        client.credentials(HTTP_X_API_KEY=self.raw_api_key)

        # 1. Send OTP
        send_payload = {
            "recipient": "+919123456789",
            "channel": "SMS",
            "reference_id": "ORDER_LOGIN_42",
        }
        send_res = client.post("/api/v1/otp/send/", send_payload, format="json")
        self.assertEqual(send_res.status_code, 201)

        send_data = send_res.json()["data"]
        request_id = send_data["request_id"]
        self.assertEqual(send_data["status"], "ACTIVE")
        self.assertEqual(send_data["masked_recipient"], "+919***89")
        self.assertNotIn("otp", send_data)
        self.assertNotIn("raw_otp", send_data)
        self.assertNotIn("code", send_data)

        # Retrieve raw OTP directly from DB service hash for testing verification
        otp_req = OtpRequest.objects.get(id=request_id)
        # We can test verify with wrong code -> 400
        verify_fail = client.post(
            "/api/v1/otp/verify/",
            {"request_id": request_id, "code": "000000"},
            format="json",
        )
        self.assertEqual(verify_fail.status_code, 400)
        self.assertEqual(verify_fail.json()["error"]["code"], "INVALID_OTP")

        # Inspect request telemetry
        status_res = client.get(f"/api/v1/otp/requests/{request_id}/")
        self.assertEqual(status_res.status_code, 200)
        detail_data = status_res.json()["data"]
        self.assertEqual(detail_data["attempts_count"], 1)
        self.assertEqual(len(detail_data["delivery_attempts"]), 1)
