import uuid
import pytest
from django.db import transaction
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.delivery.models import DeliveryAttempt, DeliveryStatus, OutboxEvent, OutboxStatus
from apps.delivery.reconciliation import DeliveryReconciliationService
from apps.delivery.relay import OutboxRelay
from apps.otp.models import OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.pricing.services import PricingService
from apps.providers.adapters.smsindiahub_live import DltValidationError, SmsIndiaHubLiveAdapter
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db(transaction=True)
class TestOutboxAndLiveProvider(TransactionTestCase):
    """
    Validation test suite for Sprint 4:
    - Transactional Outbox pattern & atomic batch claims
    - Idempotent outbox processing & double-dispatch prevention
    - SMSIndiaHub Live Provider adapter & DLT parameter validation
    - Inbound DLR webhook callback handling & replay safety
    - Ambiguous outcome reconciliation (resolving UNKNOWN to ACCEPTED or REJECTED)
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()

        suffix = uuid.uuid4().hex[:8]

        # Platform Admin
        self.superadmin = User.objects.create_user(
            email=f"admin_{suffix}@smsindiahub.in",
            password="AdminPassword2026!",
            role=UserRole.SUPER_ADMIN,
        )

        # Customer Tenant
        self.tenant = Tenant.objects.create(
            name=f"Apex Retail {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email=f"tech_{suffix}@apexretail.in",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )

        self.app = Application.objects.create(
            tenant=self.tenant,
            name=f"Apex Mobile App {suffix}",
        )
        self.api_key_obj, self.raw_api_key = ApiKey.generate(
            tenant=self.tenant,
            application=self.app,
            name="Production Key",
        )

        # Service Price: SMS = 18 paise
        ServicePrice.objects.get_or_create(
            tenant=None,
            channel=ChannelType.SMS,
            route="DEFAULT",
            defaults={
                "purchase_price_paise": 12,
                "selling_price_paise": 18,
                "effective_from": timezone.now(),
            },
        )

        # Wallet: 1,000 paise (10.00 INR)
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=1000,
            reference_id=f"SEED_APEX_{suffix}",
            actor=self.superadmin,
        )

    # -------------------------------------------------------------------------
    # 1. Transactional Outbox Event Creation & Atomic Claiming
    # -------------------------------------------------------------------------
    def test_outbox_event_creation_and_batch_claim(self):
        """
        Ensures outbox events are created transactionally with OtpRequest and claimed safely.
        """
        price_snapshot = PricingService.create_snapshot(tenant=self.tenant, channel=ChannelType.SMS)
        raw_otp = "849201"
        hashed = OtpService.hash_otp(raw_otp)

        with transaction.atomic():
            otp_req = OtpRequest.objects.create(
                tenant=self.tenant,
                application=self.app,
                channel=ChannelType.SMS,
                recipient="+919811122233",
                hashed_otp=hashed,
                status=OtpStatus.QUEUED,
                applied_price_snapshot=price_snapshot,
            )
            # Atomically reserve funds
            WalletService.reserve_funds(
                tenant=self.tenant,
                amount_paise=18,
                reference_id=str(otp_req.id),
                reference_type="OTP_ATTEMPT",
            )
            # Create Outbox Event
            event = OutboxRelay.create_outbox_event(
                otp_request=otp_req,
                raw_otp=raw_otp,
                estimated_charge_paise=18,
            )

        self.assertEqual(event.status, OutboxStatus.PENDING)
        self.assertEqual(event.payload["recipient"], "+919811122233")
        self.assertEqual(event.payload["estimated_charge_paise"], 18)
        self.assertNotIn("raw_otp", event.payload)
        self.assertIn("encrypted_otp", event.payload)
        self.assertIsNotNone(event.payload["encrypted_otp"])

        # Claim batch
        claimed_events = OutboxRelay.claim_batch(batch_size=10)
        self.assertGreaterEqual(len(claimed_events), 1)
        claimed_event = next(e for e in claimed_events if e.id == event.id)
        self.assertEqual(claimed_event.status, OutboxStatus.PROCESSING)
        self.assertIsNotNone(claimed_event.claimed_at)

    # -------------------------------------------------------------------------
    # 2. Outbox Processing & Idempotent Execution
    # -------------------------------------------------------------------------
    def test_outbox_processing_captures_wallet_and_prevents_duplicate_dispatch(self):
        """
        Processes claimed outbox event via provider adapter, captures reservation,
        and verifies that re-processing is strictly idempotent.
        """
        price_snapshot = PricingService.create_snapshot(tenant=self.tenant, channel=ChannelType.SMS)
        raw_otp = "654321"

        with transaction.atomic():
            otp_req = OtpRequest.objects.create(
                tenant=self.tenant,
                application=self.app,
                channel=ChannelType.SMS,
                recipient="+919822233344",
                hashed_otp=OtpService.hash_otp(raw_otp),
                status=OtpStatus.QUEUED,
                applied_price_snapshot=price_snapshot,
            )
            WalletService.reserve_funds(
                tenant=self.tenant,
                amount_paise=18,
                reference_id=str(otp_req.id),
                reference_type="OTP_ATTEMPT",
            )
            event = OutboxRelay.create_outbox_event(
                otp_request=otp_req,
                raw_otp=raw_otp,
                estimated_charge_paise=18,
            )

        # Process event using Live adapter in simulation mode
        live_adapter = SmsIndiaHubLiveAdapter(api_key="mock_live_key")
        success = OutboxRelay.process_event(event=event, provider_adapter=live_adapter)
        self.assertTrue(success)

        event.refresh_from_db()
        self.assertEqual(event.status, OutboxStatus.COMPLETED)
        self.assertIsNotNone(event.processed_at)
        self.assertIsNone(event.payload.get("encrypted_otp"), "Encrypted OTP must be cryptographically erased upon completion")
        self.assertNotIn("raw_otp", event.payload)

        # OtpRequest must be activated and wallet captured
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.status, OtpStatus.ACTIVE)
        self.assertIsNotNone(otp_req.activated_at)

        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 982)  # 1000 - 18 = 982
        self.assertEqual(wallet.reserved_paise, 0)

        # Re-running process_event on the same completed event must be idempotent
        repeat_success = OutboxRelay.process_event(event=event, provider_adapter=live_adapter)
        self.assertTrue(repeat_success)
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance_paise, 982, "Must not double-bill upon replay!")

    # -------------------------------------------------------------------------
    # 3. DLT Parameter Validation & Live Adapter Controls
    # -------------------------------------------------------------------------
    def test_dlt_parameter_validation_and_rejection(self):
        """
        Validates TRAI DLT regulatory constraints on sender ID and template ID.
        """
        # Valid parameters: 6 letters and 19-digit numerical template
        self.assertTrue(SmsIndiaHubLiveAdapter.validate_dlt_parameters("SIHOTP", "1407161234567890123"))

        # Invalid Sender ID: 3 letters or numbers
        with self.assertRaises(DltValidationError):
            SmsIndiaHubLiveAdapter.validate_dlt_parameters("OTP", "1407161234567890123")

        with self.assertRaises(DltValidationError):
            SmsIndiaHubLiveAdapter.validate_dlt_parameters("SIH123", "1407161234567890123")

        # Invalid Template ID: letters or short length
        with self.assertRaises(DltValidationError):
            SmsIndiaHubLiveAdapter.validate_dlt_parameters("SIHOTP", "ABC12345")

        # Live adapter rejects submission with invalid DLT parameters locally before network call
        adapter = SmsIndiaHubLiveAdapter(sender_id="INVALID_LONG_HEADER")
        result = adapter.submit_message(
            recipient="+919800000001",
            message_text="Test message",
            correlation_id="attempt_dlt_test",
        )
        self.assertEqual(result.outcome, "REJECTED")
        self.assertEqual(result.error_code, "DLT_VALIDATION_ERROR")

    # -------------------------------------------------------------------------
    # 4. Inbound DLR Webhook Callback & Replay Safety
    # -------------------------------------------------------------------------
    def test_inbound_dlr_callback_idempotency(self):
        """
        Tests webhook receipt from carrier, transition to DELIVERED,
        and replay safety.
        """
        # Create an accepted delivery attempt
        otp_req = OtpRequest.objects.create(
            tenant=self.tenant,
            application=self.app,
            channel=ChannelType.SMS,
            recipient="+919833344455",
            hashed_otp=OtpService.hash_otp("123456"),
            status=OtpStatus.ACTIVE,
        )
        attempt = DeliveryAttempt.objects.create(
            otp_request=otp_req,
            attempt_number=1,
            channel=ChannelType.SMS,
            provider_name="SmsIndiaHubLiveAdapter",
            provider_reference_id="sih_job_99887766",
            status=DeliveryStatus.ACCEPTED,
            submitted_at=timezone.now(),
            accepted_at=timezone.now(),
        )

        client = APIClient()

        # 1. First DLR Callback: DELIVRD
        dlr_payload = {
            "job_id": "sih_job_99887766",
            "mobile": "9833344455",
            "status": "DELIVRD",
            "delivered_time": "2026-11-24 16:35:00",
        }
        res1 = client.post("/api/v1/delivery/callbacks/smsindiahub/", dlr_payload, format="json")
        self.assertEqual(res1.status_code, 200)

        attempt.refresh_from_db()
        self.assertEqual(attempt.status, DeliveryStatus.DELIVERED)
        self.assertIsNotNone(attempt.delivered_at)

        # 2. Replay of same callback -> 200 OK (idempotent, no changes)
        res2 = client.post("/api/v1/delivery/callbacks/smsindiahub/", dlr_payload, format="json")
        self.assertEqual(res2.status_code, 200)
        self.assertIn("already processed", res2.json()["message"])

    # -------------------------------------------------------------------------
    # 5. Reconciliation of Ambiguous Telecom Outcomes
    # -------------------------------------------------------------------------
    def test_reconciliation_resolves_unknown_state_to_accepted_and_rejected(self):
        """
        Tests manual/automated reconciliation of attempts in UNKNOWN state:
        - Confirmed accepted -> captures wallet reservation, activates OTP.
        - Confirmed rejected -> releases wallet reservation, marks OTP rejected.
        """
        price_snapshot = PricingService.create_snapshot(tenant=self.tenant, channel=ChannelType.SMS)

        # 1. Ambiguous Attempt 1 -> Reconciled as ACCEPTED
        with transaction.atomic():
            otp1 = OtpRequest.objects.create(
                tenant=self.tenant,
                application=self.app,
                channel=ChannelType.SMS,
                recipient="+919844455566",
                hashed_otp=OtpService.hash_otp("111111"),
                status=OtpStatus.RECONCILIATION_REQUIRED,
                applied_price_snapshot=price_snapshot,
            )
            WalletService.reserve_funds(
                tenant=self.tenant,
                amount_paise=18,
                reference_id=str(otp1.id),
                reference_type="OTP_ATTEMPT",
            )
            attempt1 = DeliveryAttempt.objects.create(
                otp_request=otp1,
                attempt_number=1,
                channel=ChannelType.SMS,
                status=DeliveryStatus.UNKNOWN,
            )

        wallet = self.tenant.wallet
        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 18)

        # Reconcile as ACCEPTED
        reconciled1 = DeliveryReconciliationService.reconcile_attempt(
            attempt=attempt1,
            confirmed_accepted=True,
            notes="Carrier confirmed delivery acknowledgment ID 555444",
        )
        self.assertTrue(reconciled1)

        otp1.refresh_from_db()
        self.assertEqual(otp1.status, OtpStatus.ACTIVE)
        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 0)
        self.assertEqual(wallet.balance_paise, 982)

        # 2. Ambiguous Attempt 2 -> Reconciled as REJECTED
        with transaction.atomic():
            otp2 = OtpRequest.objects.create(
                tenant=self.tenant,
                application=self.app,
                channel=ChannelType.SMS,
                recipient="+919855566677",
                hashed_otp=OtpService.hash_otp("222222"),
                status=OtpStatus.RECONCILIATION_REQUIRED,
                applied_price_snapshot=price_snapshot,
            )
            WalletService.reserve_funds(
                tenant=self.tenant,
                amount_paise=18,
                reference_id=str(otp2.id),
                reference_type="OTP_ATTEMPT",
            )
            attempt2 = DeliveryAttempt.objects.create(
                otp_request=otp2,
                attempt_number=1,
                channel=ChannelType.SMS,
                status=DeliveryStatus.UNKNOWN,
            )

        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 18)

        # Reconcile as REJECTED
        reconciled2 = DeliveryReconciliationService.reconcile_attempt(
            attempt=attempt2,
            confirmed_accepted=False,
            notes="Provider gateway logs confirm socket dropped before submission",
        )
        self.assertTrue(reconciled2)

        otp2.refresh_from_db()
        self.assertEqual(otp2.status, OtpStatus.REJECTED)
        wallet.refresh_from_db()
        self.assertEqual(wallet.reserved_paise, 0)
        self.assertEqual(wallet.balance_paise, 982, "Released reservation leaves balance unchanged.")

    # -------------------------------------------------------------------------
    # 6. Critical Security Verifications (FINDING-01 & FINDING-02)
    # -------------------------------------------------------------------------
    def test_outbox_payload_is_encrypted_and_contains_no_plaintext_otp(self):
        """
        Verifies FINDING-01 fix:
        OutboxEvent payload MUST NEVER contain plaintext 'raw_otp'.
        Must contain valid AES-256-GCM ciphertext in 'encrypted_otp'.
        """
        import base64
        from apps.otp.crypto import decrypt_otp_code

        raw_otp = "998877"
        otp_req = OtpRequest.objects.create(
            tenant=self.tenant,
            application=self.app,
            channel=ChannelType.SMS,
            recipient="+919811122299",
            hashed_otp=OtpService.hash_otp(raw_otp),
            status=OtpStatus.QUEUED,
        )
        event = OutboxRelay.create_outbox_event(
            otp_request=otp_req,
            raw_otp=raw_otp,
            estimated_charge_paise=18,
        )

        # Assert no plaintext OTP anywhere in payload
        self.assertNotIn("raw_otp", event.payload)
        self.assertIn("encrypted_otp", event.payload)
        self.assertNotIn(raw_otp, str(event.payload))

        # Assert encrypted_otp can be decrypted with matching tenant & request IDs
        decrypted = decrypt_otp_code(
            base64.b64decode(event.payload["encrypted_otp"]),
            tenant_id=str(self.tenant.id),
            request_id=str(otp_req.id),
        )
        self.assertEqual(decrypted, raw_otp)

    def test_outbox_tampered_payload_fails_closed_to_dead_letter(self):
        """
        Verifies that tampered or corrupted encrypted OTP material fails closed to DEAD_LETTER.
        """
        raw_otp = "123456"
        otp_req = OtpRequest.objects.create(
            tenant=self.tenant,
            application=self.app,
            channel=ChannelType.SMS,
            recipient="+919811122288",
            hashed_otp=OtpService.hash_otp(raw_otp),
            status=OtpStatus.QUEUED,
        )
        event = OutboxRelay.create_outbox_event(
            otp_request=otp_req,
            raw_otp=raw_otp,
            estimated_charge_paise=18,
        )

        # Corrupt the ciphertext
        event.payload["encrypted_otp"] = "dGFtcGVyZWRfYmFzZTY0X2RhdGE="
        event.save(update_fields=["payload"])

        success = OutboxRelay.process_event(event=event)
        self.assertFalse(success)
        event.refresh_from_db()
        self.assertEqual(event.status, OutboxStatus.DEAD_LETTER)
        self.assertIn("Decryption failure", event.error_message)

    def test_smsindiahub_live_adapter_uses_http_post_not_get(self):
        """
        Verifies FINDING-02 fix & exact /api/mt/SendSMS gateway parameters:
        SmsIndiaHubLiveAdapter MUST dispatch via HTTP POST with form-encoded body,
        NEVER exposing APIKey or OTP in URL query parameters via HTTP GET.
        """
        from unittest.mock import MagicMock, patch

        adapter = SmsIndiaHubLiveAdapter(
            api_key="secret_live_telecom_key_12345",
            sender_id="SIHOTP",
            dlt_entity_id="1001376214913784124",
            base_url="https://cloud.smsindiahub.in/api/mt/SendSMS",
        )

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"ErrorCode": "000", "ErrorMessage": "Success", "JobId": "sih_test_job_123"}'
        mock_response.json.return_value = {"ErrorCode": "000", "ErrorMessage": "Success", "JobId": "sih_test_job_123"}

        with patch("apps.providers.adapters.smsindiahub_live.requests.post", return_value=mock_response) as mock_post, \
             patch("apps.providers.adapters.smsindiahub_live.requests.get") as mock_get:

            result = adapter.submit_message(
                recipient="+919811122233",
                message_text="Your OTP is 776655. Valid for 5 minutes.",
                correlation_id="attempt_post_test_01",
                metadata={"template_id": "1007259412996365221", "sender_id": "SIHOTP"},
            )

            # Assert requests.get was NEVER called
            mock_get.assert_not_called()

            # Assert requests.post was called exactly once with permanent /api/mt/SendSMS URL
            mock_post.assert_called_once()
            self.assertEqual(mock_post.call_args[0][0], "https://cloud.smsindiahub.in/api/mt/SendSMS")
            call_kwargs = mock_post.call_args[1]

            # Verify POST payload is in data dictionary (form-encoded body)
            self.assertEqual(call_kwargs.get("headers"), {"Content-Type": "application/x-www-form-urlencoded"})
            self.assertIn("data", call_kwargs)
            post_data = call_kwargs["data"]
            self.assertEqual(post_data["APIKey"], "secret_live_telecom_key_12345")
            self.assertEqual(post_data["senderid"], "SIHOTP")
            self.assertEqual(post_data["channel"], "Trans")
            self.assertEqual(post_data["DCS"], "0")
            self.assertEqual(post_data["flashsms"], "0")
            self.assertEqual(post_data["number"], "919811122233")
            self.assertEqual(post_data["text"], "Your OTP is 776655. Valid for 5 minutes.")
            self.assertEqual(post_data["DLTTemplateId"], "1007259412996365221")
            self.assertEqual(post_data["route"], "0")
            self.assertEqual(post_data["PEId"], "1001376214913784124")

            # Verify submission result
            self.assertEqual(result.outcome, "ACCEPTED")
            self.assertEqual(result.provider_reference_id, "sih_test_job_123")
