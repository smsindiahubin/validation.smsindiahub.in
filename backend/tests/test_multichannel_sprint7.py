from datetime import timedelta
import pytest
from django.core.exceptions import ValidationError
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.delivery.fallback import ChannelFallbackService, FallbackAction
from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.providers.adapters.email_provider import EmailProviderAdapter
from apps.providers.adapters.voice_provider import VoiceProviderAdapter
from apps.providers.adapters.whatsapp_provider import WhatsAppProviderAdapter
from apps.tenants.models import Tenant, TenantType
from apps.wallet.models import WalletTransaction
from apps.wallet.services import WalletService
from common.exceptions import (
    InvalidOtpException,
    InvalidOtpStatusException,
    OtpExpiredException,
    OtpLockedException,
    RecipientCooldownException,
    UnsupportedFallbackActionException,
    ValidationException,
)


@pytest.mark.django_db(transaction=True)
class TestMultiChannelAndFallbackSprint7(TransactionTestCase):
    """
    Comprehensive Validation Test Suite for Sprint 7 Deep Remediation:
    - Multi-channel OTP Ingestion & Dispatch (Email, WhatsApp, Voice)
    - Zero Plaintext Storage & Strict Rejection of Unsupported REUSE Action
    - Atomic Invalidation of Previous Digest During REGENERATE
    - Abuse Protection: Cumulative Attempt Limits Preserved Across Channels
    - Anti-Redirection: Blocking Unauthorized custom_recipient Tampering
    - Fallback Cooldown & Idempotency Enforcement
    - Single Active OTP per (Tenant, App, Recipient) Guarantee
    - Financial Ledger Immutability (QuerySet.update / delete blocked)
    - Terminal State Protection (VERIFIED / LOCKED / EXPIRED cannot fallback)
    - Public REST API Contracts (/api/v1/otp/fallback/)
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()

        # 1. Superadmin & Customer Tenant
        self.superadmin = User.objects.create_user(
            email="platform.admin@smsindiahub.in",
            password="AdminPassword2026!",
            role=UserRole.SUPER_ADMIN,
        )

        self.tenant = Tenant.objects.create(
            name="Apex Financial Technologies Ltd",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email="lead.dev@apexfin.in",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )

        # 2. Application & API Key
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="Apex Banking Portal",
        )
        self.api_key_obj, self.raw_api_key = ApiKey.generate(
            tenant=self.tenant,
            application=self.app,
            name="Production Key Sprint 7",
        )

        # 3. Default OTP Policy
        self.policy = OtpPolicy.objects.create(
            tenant=self.tenant,
            name="Apex Policy",
            otp_length=6,
            alphabet="NUMERIC",
            ttl_seconds=300,
            max_attempts=3,
            cooldown_seconds=10,
            max_queue_age_seconds=60,
            is_default=True,
        )

        # 4. Multi-Channel Pricing Configurations (in paise)
        now = timezone.now()
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=18,
            effective_from=now,
        )
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.WHATSAPP,
            route="DEFAULT",
            purchase_price_paise=16,
            selling_price_paise=25,
            effective_from=now,
        )
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.VOICE,
            route="DEFAULT",
            purchase_price_paise=22,
            selling_price_paise=35,
            effective_from=now,
        )
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.EMAIL,
            route="DEFAULT",
            purchase_price_paise=2,
            selling_price_paise=6,
            effective_from=now,
        )

        # 5. Seed Wallet with 5,000 paise (50.00 INR)
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=5000,
            reference_id="SEED_WALLET_5000",
            actor=self.superadmin,
        )

    # =========================================================================
    # 1. Multi-Channel Ingestion & Dispatch
    # =========================================================================

    def test_email_otp_dispatch_and_verification(self):
        """
        Validates OTP generation, transactional email dispatch via adapter,
        activation upon acceptance, and verification against keyed digest.
        """
        recipient_email = "user.auth@apexfin.in"
        otp_req, raw_otp, is_dup = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient_email,
            channel=ChannelType.EMAIL,
        )

        self.assertFalse(is_dup)
        self.assertIsNotNone(raw_otp)
        self.assertEqual(len(raw_otp), 6)
        self.assertEqual(otp_req.channel, ChannelType.EMAIL)
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)

        attempt = otp_req.delivery_attempts.first()
        self.assertIsNotNone(attempt)
        self.assertEqual(attempt.channel, ChannelType.EMAIL)
        self.assertEqual(attempt.status, DeliveryStatus.ACCEPTED)
        self.assertTrue(attempt.provider_reference_id.startswith("EMAIL-ACK-"))

        # Financial capture (6 paise deducted: 5000 - 6 = 4994)
        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 4994)

        # Verify code
        result = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=raw_otp,
        )
        self.assertEqual(result["status"], OtpStatus.VERIFIED)

    def test_whatsapp_otp_dispatch_and_verification(self):
        """
        Validates WhatsApp Business dispatch via adapter with E.164 phone recipient.
        """
        recipient_phone = "+919876599991"
        otp_req, raw_otp, is_dup = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient_phone,
            channel=ChannelType.WHATSAPP,
        )

        self.assertFalse(is_dup)
        self.assertEqual(otp_req.channel, ChannelType.WHATSAPP)
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)

        attempt = otp_req.delivery_attempts.first()
        self.assertEqual(attempt.channel, ChannelType.WHATSAPP)
        self.assertEqual(attempt.status, DeliveryStatus.ACCEPTED)
        self.assertTrue(attempt.provider_reference_id.startswith("wamid."))

        # Financial capture (25 paise deducted: 5000 - 25 = 4975)
        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 4975)

        # Successful verification
        result = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=raw_otp,
        )
        self.assertEqual(result["status"], OtpStatus.VERIFIED)

    def test_voice_otp_simulated_rejection_charges_funds(self):
        """
        Provider rejection on Voice OTP captures/deducts the reserved fee (35 paise)
        and sets status to REJECTED.
        """
        recipient_phone = "+919876500000"
        otp_req, raw_otp, is_dup = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient_phone,
            channel=ChannelType.VOICE,
        )

        self.assertEqual(otp_req.status, OtpStatus.REJECTED)
        attempt = otp_req.delivery_attempts.first()
        self.assertEqual(attempt.status, DeliveryStatus.REJECTED)
        self.assertEqual(attempt.error_code, "LINE_BUSY_OR_UNREACHABLE")

        # Voice selling_price_paise (35p) deducted from 5000 -> 4965
        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 4965)
        self.assertEqual(wallet.reserved_paise, 0)

    def test_rejected_messages_charged_across_sms_whatsapp_voice_email_not_missed_call(self):
        """
        REJECTED attempts across SMS, WHATSAPP, VOICE, and EMAIL capture their
        configured fee in Wallet + Reports + CSV, while unverified MISSED_CALL charges 0.
        """
        from apps.pricing.services import PricingService
        from apps.providers.adapters.base import ProviderOutcome, ProviderSubmissionResult
        from apps.reporting.services import ReportingService
        from apps.telephony.models import MissedCallNumber, MissedCallVerificationRequest, VerificationStatus
        from apps.wallet.models import TransactionType

        class RejectingAdapter:
            def submit_message(self, recipient, message_text, correlation_id, metadata=None):
                return ProviderSubmissionResult(
                    outcome=ProviderOutcome.REJECTED,
                    error_code="PROVIDER_REJECTED",
                    error_message="Simulated rejection",
                    raw_response_redacted={"rejected": True},
                )

        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.MISSED_CALL,
            route="DEFAULT",
            purchase_price_paise=10,
            selling_price_paise=15,
            effective_from=timezone.now(),
        )
        # Ensure EMAIL price has deterministic selling_price_paise (e.g. 5p from setUp or resolve)
        email_price = PricingService.resolve_price(self.tenant, channel=ChannelType.EMAIL).selling_price_paise
        expected_total_paise = 18 + 25 + 35 + email_price

        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        start_bal = wallet.balance_paise

        for ch, rcpt in (
            (ChannelType.SMS, "+919876511101"),
            (ChannelType.WHATSAPP, "+919876511102"),
            (ChannelType.VOICE, "+919876511103"),
            (ChannelType.EMAIL, "rej@example.com"),
        ):
            req, _, _ = OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=rcpt,
                channel=ch,
                provider_adapter=RejectingAdapter(),
            )
            self.assertEqual(req.status, OtpStatus.REJECTED)

        # Missed Call EXPIRED/FAILED without inbound ring charges 0
        did = MissedCallNumber.objects.create(
            phone_number="+918047112233",
            assigned_tenant=self.tenant,
            is_active=True,
        )
        MissedCallVerificationRequest.objects.create(
            tenant=self.tenant,
            recipient_phone="+919876511104",
            assigned_number=did,
            status=VerificationStatus.EXPIRED,
            validity_seconds=300,
            expires_at=timezone.now() - timedelta(minutes=1),
        )

        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 0)
        self.assertEqual(wallet.balance_paise, start_bal - expected_total_paise)
        self.assertEqual(
            WalletTransaction.objects.filter(
                tenant=self.tenant, transaction_type=TransactionType.CAPTURE
            ).count(),
            4,
        )

        usage = ReportingService.get_tenant_usage_summary(self.tenant)
        self.assertEqual(usage["total_spent_paise"], expected_total_paise)
        activity = ReportingService.get_tenant_transactions(self.tenant, limit=20)
        by_ch = {row["channel"]: row for row in activity}
        self.assertEqual(by_ch["SMS"]["charged_paise"], 18)
        self.assertEqual(by_ch["WHATSAPP"]["charged_paise"], 25)
        self.assertEqual(by_ch["VOICE"]["charged_paise"], 35)
        self.assertEqual(by_ch["EMAIL"]["charged_paise"], email_price)
        self.assertEqual(by_ch["MISSED_CALL"]["charged_paise"], 0)

        csv_out = ReportingService.export_activity_csv(self.tenant)
        self.assertIn("0.35", csv_out)
        self.assertIn("0.25", csv_out)
        self.assertIn("0.18", csv_out)

    # =========================================================================
    # 2. Critical Audit: REUSE Rejection & REGENERATE Invariants
    # =========================================================================

    def test_fallback_with_code_reuse_is_strictly_rejected(self):
        """
        PROVES AUDIT FINDING: Under zero-plaintext HMAC storage, the server cannot
        recover or retransmit the raw code. Attempting 'REUSE' must be rejected
        with UnsupportedFallbackActionException.
        """
        recipient = "+919876510001"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        with self.assertRaises(UnsupportedFallbackActionException) as ctx:
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REUSE,
            )

        self.assertIn("Same-code OTP reuse is unsupported", str(ctx.exception.detail))

    def test_fallback_with_code_regeneration_atomically_invalidates_old_code_and_preserves_attempts(self):
        """
        Tests that REGENERATE:
        1. Atomically invalidates the old code in DB before dispatch.
        2. Generates a fresh code that verifies successfully.
        3. Preserves cumulative attempt counts (anti-abuse protection).
        """
        recipient = "+919876510002"
        otp_req, old_code, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )
        old_digest = otp_req.hashed_otp

        # Customer makes 1 incorrect attempt on SMS
        try:
            OtpService.verify_otp(tenant=self.tenant, request_id=str(otp_req.id), candidate_code="000000")
        except InvalidOtpException:
            pass

        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 1)

        # Trigger fallback to VOICE with REGENERATE (bypass cooldown by setting submitted_at)
        last_att = otp_req.delivery_attempts.first()
        last_att.submitted_at = timezone.now() - timedelta(seconds=15)
        last_att.save()

        fallback_res = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            target_channel=ChannelType.VOICE,
            otp_action=FallbackAction.REGENERATE,
        )

        new_code = fallback_res["raw_code"]
        self.assertIsNotNone(new_code)
        self.assertNotEqual(new_code, old_code)

        otp_req.refresh_from_db()
        self.assertNotEqual(otp_req.hashed_otp, old_digest)
        self.assertEqual(otp_req.channel, ChannelType.VOICE)
        # Abuse invariant: attempt counter MUST be preserved, not wiped to zero!
        self.assertEqual(otp_req.attempts_count, 1)

        # 1. Old code MUST be rejected
        with self.assertRaises(InvalidOtpException):
            OtpService.verify_otp(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                candidate_code=old_code,
            )

        # 2. New code MUST verify successfully
        verify_res = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=new_code,
        )
        self.assertEqual(verify_res["status"], OtpStatus.VERIFIED)

        # Financial check: 5000 - 18 (SMS) - 35 (VOICE) = 4947 paise
        self.tenant.wallet.refresh_from_db()
        self.assertEqual(self.tenant.wallet.balance_paise, 4947)

    # =========================================================================
    # 3. Security: Anti-Redirection & Recipient Authorization
    # =========================================================================

    def test_fallback_unauthorized_custom_recipient_redirection_blocked(self):
        """
        PROVES SECURITY AUDIT: An attacker cannot divert an existing OTP request
        to an arbitrary phone number or unauthorized email.
        """
        initial_phone = "+919876510003"
        otp_req, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=initial_phone,
            channel=ChannelType.SMS,
        )

        # Bypass cooldown for test
        last_att = otp_req.delivery_attempts.first()
        last_att.submitted_at = timezone.now() - timedelta(seconds=15)
        last_att.save()

        # 1. Attempting to redirect to a different phone number MUST FAIL
        with self.assertRaises(ValidationException) as ctx:
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REGENERATE,
                custom_recipient="+919999999999",
            )
        self.assertIn("Redirecting OTP to a different phone destination is strictly prohibited", str(ctx.exception.detail))

        # 2. Attempting to fallback to EMAIL without pre-authorized email MUST FAIL
        with self.assertRaises(ValidationException):
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.EMAIL,
                otp_action=FallbackAction.REGENERATE,
                custom_recipient="attacker@evil.com",
            )

    def test_fallback_cross_channel_to_email_with_authorized_recipient(self):
        """
        Tests fallback to EMAIL when pre-authorized in request metadata.
        """
        initial_phone = "+919876510004"
        otp_req, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=initial_phone,
            channel=ChannelType.SMS,
        )
        otp_req.metadata["authorized_email"] = "valid.user@apexfin.in"
        otp_req.save(update_fields=["metadata"])

        last_att = otp_req.delivery_attempts.first()
        last_att.submitted_at = timezone.now() - timedelta(seconds=15)
        last_att.save()

        fallback_res = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            target_channel=ChannelType.EMAIL,
            otp_action=FallbackAction.REGENERATE,
            custom_recipient="valid.user@apexfin.in",
        )

        self.assertEqual(fallback_res["fallback_channel"], ChannelType.EMAIL)
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.recipient, "valid.user@apexfin.in")

        # Verify new regenerated code
        new_code = fallback_res["raw_code"]
        verify_res = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=new_code,
        )
        self.assertEqual(verify_res["status"], OtpStatus.VERIFIED)

    def test_fallback_recipient_cooldown_enforced(self):
        """
        Rapid sequential fallback calls to the same recipient must be throttled.
        """
        recipient = "+919876510005"
        otp_req, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Immediate fallback should fail cooldown
        with self.assertRaises(RecipientCooldownException):
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REGENERATE,
            )

    def test_fallback_rejected_on_terminal_states(self):
        """
        Invariant: terminal OTP states (VERIFIED, LOCKED, EXPIRED) cannot trigger fallback.
        """
        recipient = "+919876510006"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # 1. Verify OTP to make it terminal
        OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=raw_otp,
        )

        # Attempting fallback on VERIFIED OTP must raise InvalidOtpStatusException
        with self.assertRaises(InvalidOtpStatusException):
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REGENERATE,
            )

        # 2. Test LOCKED OTP
        otp_req2, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient="+919876510007",
            channel=ChannelType.SMS,
        )
        # Lock by 3 failed attempts
        for _ in range(3):
            try:
                OtpService.verify_otp(tenant=self.tenant, request_id=str(otp_req2.id), candidate_code="000000")
            except Exception:
                pass
        otp_req2.refresh_from_db()
        self.assertEqual(otp_req2.status, OtpStatus.LOCKED)

        with self.assertRaises(OtpLockedException):
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req2.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REGENERATE,
            )

    # =========================================================================
    # 4. Invariants: Single Active OTP & Ledger Immutability
    # =========================================================================

    def test_single_active_otp_per_recipient_atomically_expires_prior_active(self):
        """
        PROVES ATOMICITY: Requesting a new OTP for the same recipient atomically
        expires the prior active request.
        """
        recipient = "+919876510008"
        otp_req1, code1, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )
        self.assertEqual(otp_req1.status, OtpStatus.ACTIVE)

        # Advance time beyond cooldown
        otp_req1.created_at = timezone.now() - timedelta(seconds=15)
        otp_req1.save(update_fields=["created_at"])

        # Create second OTP for same recipient
        otp_req2, code2, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        otp_req1.refresh_from_db()
        otp_req2.refresh_from_db()

        # OTP 1 MUST be atomically EXPIRED
        self.assertEqual(otp_req1.status, OtpStatus.EXPIRED)
        # OTP 2 is ACTIVE
        self.assertEqual(otp_req2.status, OtpStatus.ACTIVE)

        # Code 1 must fail verification with OtpExpiredException
        with self.assertRaises(OtpExpiredException):
            OtpService.verify_otp(tenant=self.tenant, request_id=str(otp_req1.id), candidate_code=code1)

        # Code 2 must succeed
        res = OtpService.verify_otp(tenant=self.tenant, request_id=str(otp_req2.id), candidate_code=code2)
        self.assertEqual(res["status"], OtpStatus.VERIFIED)

    def test_financial_ledger_queryset_update_and_delete_blocked(self):
        """
        PROVES LEDGER IMMUTABILITY: WalletTransaction records cannot be mutated
        or deleted via QuerySet.update() or QuerySet.delete().
        """
        tx = WalletTransaction.objects.filter(tenant=self.tenant).first()
        self.assertIsNotNone(tx)

        # 1. QuerySet.update() MUST raise ValidationError
        with self.assertRaises(ValidationError):
            WalletTransaction.objects.filter(id=tx.id).update(amount_paise=999999)

        # 2. QuerySet.delete() MUST raise ValidationError
        with self.assertRaises(ValidationError):
            WalletTransaction.objects.filter(id=tx.id).delete()

    # =========================================================================
    # 5. Public REST API Endpoint (/api/v1/otp/fallback/)
    # =========================================================================

    def test_fallback_rest_api_endpoint(self):
        """
        Tests the authenticated public API POST /api/v1/otp/fallback/
        """
        client = APIClient()
        client.credentials(HTTP_X_API_KEY=self.raw_api_key)

        # Step 1: Send initial OTP via API
        send_resp = client.post(
            "/api/v1/otp/send/",
            {
                "recipient": "+919876510009",
                "channel": "SMS",
            },
            format="json",
        )
        self.assertEqual(send_resp.status_code, 201)
        request_id = send_resp.data["data"]["request_id"]

        # Advance cooldown for test
        req = OtpRequest.objects.get(id=request_id)
        last_att = req.delivery_attempts.first()
        last_att.submitted_at = timezone.now() - timedelta(seconds=15)
        last_att.save()

        # Step 2: Trigger Fallback via API with REGENERATE
        fallback_resp = client.post(
            "/api/v1/otp/fallback/",
            {
                "request_id": request_id,
                "target_channel": "WHATSAPP",
                "otp_action": "REGENERATE",
            },
            format="json",
        )
        self.assertEqual(fallback_resp.status_code, 200)
        self.assertEqual(fallback_resp.data["status"], "success")
        self.assertEqual(fallback_resp.data["data"]["fallback_channel"], "WHATSAPP")
        self.assertEqual(fallback_resp.data["data"]["attempt_number"], 2)

        # Step 3: Inspect Request Detail via API
        detail_resp = client.get(
            f"/api/v1/otp/requests/{request_id}/",
        )
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(len(detail_resp.data["data"]["delivery_attempts"]), 2)
