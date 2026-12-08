import concurrent.futures
import re
import uuid
from datetime import timedelta
import pytest
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import connection
from django.test import override_settings, TransactionTestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.audit.models import AuditAction, AuditLog
from apps.delivery.fallback import ChannelFallbackService, FallbackAction
from apps.delivery.models import DeliveryAttempt, DeliveryStatus
from apps.otp.crypto import decrypt_otp_code, encrypt_otp_code, get_key_ring, get_encryption_key
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.tenants.models import Tenant, TenantType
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
class TestCustomerOtpSettingsSprint8(TransactionTestCase):
    """
    Validation test suite for Sprint 8: Customer-Configurable OTP Engine Settings,
    Policy Management, and Secure REUSE Envelope Encryption.

    Covers:
    1. Cryptographically secure 4, 6, and 8-digit OTP generation and leading-zero preservation
    2. Generation profiles (NUMERIC vs ALPHANUMERIC_NO_AMBIGUOUS) and voice channel constraints
    3. TTL validity boundaries (30s to 900s) and expiration lifecycle
    4. Max attempts lockout (1-10) and 4-digit entropy protection (<= 5 attempts)
    5. Resend limits (1-5) and cooldown intervals (15s to 300s)
    6. Sliding-window recipient rate limits and daily recipient quotas
    7. Configurable channel enablement enforcement
    8. Secure same-code REUSE via AES-256-GCM envelope encryption (zero plaintext in DB, zero validity extension)
    9. Cryptographic erasure of transient material upon terminal state (VERIFIED, EXPIRED, LOCKED)
    10. REGENERATE action: atomic invalidation of old digest and preservation of attempt counters
    11. Authenticated Policy Management REST API (GET, PUT, PATCH /api/v1/otp/policy/) and AuditLog generation
    12. Multi-tenant isolation for policy management
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()

        # Platform Super Admin
        self.superadmin = User.objects.create_user(
            email="platform.sec@smsindiahub.in",
            password="AdminPassword2026!",
            role=UserRole.SUPER_ADMIN,
        )

        # Customer Tenant 1 & Admin User
        self.tenant = Tenant.objects.create(
            name="FinCore Solutions Pvt Ltd",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user = User.objects.create_user(
            email="admin@fincore.in",
            password="FinCorePassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )

        # Application & Scoped API Key for Tenant 1
        self.app = Application.objects.create(
            tenant=self.tenant,
            name="FinCore Auth Gateway",
            app_id="app_fincore_auth",
        )
        self.api_key_obj, self.raw_api_key = ApiKey.generate(
            tenant=self.tenant,
            application=self.app,
            name="FinCore Production Key",
        )

        # Customer Tenant 2 (for multi-tenant isolation tests)
        self.tenant2 = Tenant.objects.create(
            name="HealthPulse Networks Ltd",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user2 = User.objects.create_user(
            email="admin@healthpulse.in",
            password="HealthPulse2026!",
            role=UserRole.CUSTOMER,
            tenant=self.tenant2,
        )
        self.app2 = Application.objects.create(
            tenant=self.tenant2,
            name="HealthPulse Portal",
            app_id="app_healthpulse_portal",
        )
        self.api_key_obj2, self.raw_api_key2 = ApiKey.generate(
            tenant=self.tenant2,
            application=self.app2,
            name="HealthPulse Key",
        )

        # Seed Service Prices for SMS, WhatsApp, Voice, Email
        now = timezone.now()
        for ch, p_price, s_price in [
            (ChannelType.SMS, 12, 18),
            (ChannelType.WHATSAPP, 18, 25),
            (ChannelType.VOICE, 22, 35),
            (ChannelType.EMAIL, 3, 6),
        ]:
            ServicePrice.objects.create(
                tenant=None,
                channel=ch,
                route="DEFAULT",
                purchase_price_paise=p_price,
                selling_price_paise=s_price,
                effective_from=now,
            )

        # Seed Wallets with 100.00 INR (10,000 paise)
        WalletService.credit_wallet(
            tenant=self.tenant,
            amount_paise=10000,
            reference_id="SEED_FINCORE_10000",
            actor=self.superadmin,
        )
        WalletService.credit_wallet(
            tenant=self.tenant2,
            amount_paise=10000,
            reference_id="SEED_HEALTHPULSE_10000",
            actor=self.superadmin,
        )

    # =========================================================================
    # 1. Configurable Lengths, Leading-Zero Preservation & Alphanumeric Rules
    # =========================================================================

    def test_configurable_otp_lengths_and_leading_zero_preservation(self):
        """
        Tests that 4, 6, and 8 digit OTPs are generated strictly as zero-padded strings,
        matching length invariants without numeric integer truncation.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)

        for length in [4, 6, 8]:
            policy.otp_length = length
            policy.clean()
            policy.save()

            codes = [
                OtpService.generate_raw_code(
                    length=policy.otp_length,
                    alphabet_type=policy.alphabet,
                    generation_rule=policy.generation_rule,
                )
                for _ in range(50)
            ]

            for code in codes:
                self.assertIsInstance(code, str)
                self.assertEqual(len(code), length)
                self.assertTrue(re.match(rf"^\d{{{length}}}$", code))

    def test_generation_profiles_numeric_vs_alphanumeric_no_ambiguous(self):
        """
        Tests generation profiles:
        - NUMERIC_STANDARD: digits only
        - ALPHANUMERIC_NO_AMBIGUOUS: uppercase letters and digits excluding 0, O, 1, I, l
        """
        for _ in range(50):
            numeric_code = OtpService.generate_raw_code(6, "NUMERIC", "NUMERIC_STANDARD")
            self.assertTrue(re.match(r"^\d{6}$", numeric_code))

            alpha_code = OtpService.generate_raw_code(6, "ALPHANUMERIC", "ALPHANUMERIC_NO_AMBIGUOUS")
            self.assertEqual(len(alpha_code), 6)
            # Ensure excluded ambiguous characters never appear
            for ambiguous in ["0", "O", "o", "1", "I", "l"]:
                self.assertNotIn(ambiguous, alpha_code)

    def test_voice_channel_rejects_alphanumeric_alphabet(self):
        """
        Validates platform security invariant: Voice channel cannot pronounce
        alphanumeric codes; attempting to configure this raises ValidationError.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.alphabet = "ALPHANUMERIC"
        policy.allowed_channels = ["SMS", "VOICE"]

        with self.assertRaises(ValidationError) as ctx:
            policy.clean()
        self.assertIn("Voice channel does not support alphanumeric", str(ctx.exception))

    # =========================================================================
    # 2. Platform Security Boundaries (TTL, Attempts, Cooldown, Resend Limits)
    # =========================================================================

    def test_ttl_validity_boundaries(self):
        """
        Validates that TTL validity must strictly be within [30, 900] seconds.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)

        # Below minimum (20s)
        policy.ttl_seconds = 20
        with self.assertRaises(ValidationError):
            policy.clean()

        # Above maximum (1200s)
        policy.ttl_seconds = 1200
        with self.assertRaises(ValidationError):
            policy.clean()

        # Boundary values (30s, 900s) pass
        policy.ttl_seconds = 30
        policy.clean()

        policy.ttl_seconds = 900
        policy.clean()

    def test_four_digit_otp_restricts_max_attempts_to_five(self):
        """
        Anti-brute-force entropy protection: 4-digit OTPs have only 10,000 combinations,
        so max_attempts is capped at 5.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.otp_length = 4
        policy.max_attempts = 6

        with self.assertRaises(ValidationError) as ctx:
            policy.clean()
        self.assertIn("cannot permit more than 5 verification attempts", str(ctx.exception))

        # 5 attempts is permitted
        policy.max_attempts = 5
        policy.clean()

    def test_resend_cooldown_and_resend_limits_boundaries(self):
        """
        Enforces 15s <= cooldown_seconds <= 300s, and 1 <= resend_limit <= 5.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)

        policy.cooldown_seconds = 10
        with self.assertRaises(ValidationError):
            policy.clean()

        policy.cooldown_seconds = 350
        with self.assertRaises(ValidationError):
            policy.clean()

        policy.cooldown_seconds = 60
        policy.resend_limit = 0
        with self.assertRaises(ValidationError):
            policy.clean()

        policy.resend_limit = 6
        with self.assertRaises(ValidationError):
            policy.clean()

        policy.resend_limit = 4
        policy.clean()

    # =========================================================================
    # 3. Recipient Rate Limits (Sliding Window & Daily Limit)
    # =========================================================================

    def test_sliding_window_recipient_rate_limiting(self):
        """
        Verifies that recipient requests exceeding the sliding-window threshold
        are blocked with RecipientCooldownException.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.cooldown_seconds = 15
        policy.max_recipient_requests_per_window = 2
        policy.recipient_window_seconds = 3600
        policy.max_daily_requests_per_recipient = 10
        policy.save()

        recipient = "+919876500111"

        # Request 1: succeeds
        OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Advance clock beyond cooldown but within sliding window
        OtpRequest.objects.filter(recipient=recipient).update(
            created_at=timezone.now() - timedelta(seconds=20)
        )

        # Request 2: succeeds
        OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Advance clock beyond cooldown but still within window
        OtpRequest.objects.filter(recipient=recipient).update(
            created_at=timezone.now() - timedelta(seconds=20)
        )

        # Request 3: blocked by sliding-window limit (2 requests per window)
        with self.assertRaises(RecipientCooldownException) as ctx:
            OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=recipient,
                channel=ChannelType.SMS,
            )
        self.assertIn("reached the limit of 2 OTP requests", str(ctx.exception.detail))

    def test_daily_recipient_rate_limiting(self):
        """
        Verifies that recipient requests exceeding the daily quota
        are rejected with RecipientCooldownException.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.cooldown_seconds = 15
        policy.max_recipient_requests_per_window = 5
        policy.max_daily_requests_per_recipient = 3
        policy.save()

        recipient = "+919876500222"

        # Create 3 requests spaced past cooldown
        for _ in range(3):
            OtpRequest.objects.filter(recipient=recipient).update(
                created_at=timezone.now() - timedelta(seconds=20)
            )
            OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=recipient,
                channel=ChannelType.SMS,
            )

        # 4th request within 24 hours fails
        OtpRequest.objects.filter(recipient=recipient).update(
            created_at=timezone.now() - timedelta(seconds=20)
        )
        with self.assertRaises(RecipientCooldownException) as ctx:
            OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=recipient,
                channel=ChannelType.SMS,
            )
        self.assertIn("reached the daily limit of 3 OTP requests", str(ctx.exception.detail))

    # =========================================================================
    # 4. Configurable Channel Enablement
    # =========================================================================

    def test_disallowed_channel_is_rejected(self):
        """
        Validates that requests using a channel disabled in the tenant's policy
        are rejected with ValidationException.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.allowed_channels = ["SMS", "WHATSAPP"]
        policy.save()

        recipient = "+919876500333"

        # Voice is not in allowed_channels
        with self.assertRaises(ValidationException) as ctx:
            OtpService.create_and_dispatch_otp(
                tenant=self.tenant,
                application=self.app,
                recipient=recipient,
                channel=ChannelType.VOICE,
            )
        self.assertIn("Channel 'VOICE' is not enabled", str(ctx.exception.detail))

    # =========================================================================
    # 5. Secure REUSE via AES-256-GCM Envelope Encryption
    # =========================================================================

    def test_secure_reuse_with_aes_256_gcm_envelope_encryption(self):
        """
        Validates end-to-end secure same-code REUSE:
        1. When policy enables REUSE, OtpRequest stores AES-256-GCM encrypted material (never plaintext).
        2. Authoritative verification digest in DB is HMAC-SHA256.
        3. Fallback with REUSE decrypts code, sends same code on target channel.
        4. Expiration date and activated_at are strictly preserved (no validity extension).
        5. Verification with reused code succeeds.
        6. Cryptographic erasure wipes encrypted material upon verification.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.fallback_otp_action = "REUSE"
        policy.resend_limit = 3
        policy.save()

        recipient = "+919876500444"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Invariant 1: Keyed HMAC digest is stored in DB
        self.assertEqual(len(otp_req.hashed_otp), 64)
        self.assertNotEqual(otp_req.hashed_otp, raw_otp)

        # Invariant 2: Encrypted material is stored as binary ciphertext
        self.assertIsNotNone(otp_req.encrypted_otp_material)
        self.assertIsInstance(otp_req.encrypted_otp_material, bytes)

        # Invariant 3: Verify envelope encryption round-trip
        decrypted = decrypt_otp_code(
            otp_req.encrypted_otp_material,
            str(self.tenant.id),
            str(otp_req.id),
        )
        self.assertEqual(decrypted, raw_otp)

        # Record original timestamp invariants
        original_activated_at = otp_req.activated_at
        original_expires_at = otp_req.expires_at

        # Fast forward past cooldown to allow fallback
        DeliveryAttempt.objects.filter(otp_request=otp_req).update(
            submitted_at=timezone.now() - timedelta(seconds=70)
        )

        # Trigger Fallback with REUSE to WhatsApp
        fallback_res = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            target_channel=ChannelType.WHATSAPP,
            otp_action=FallbackAction.REUSE,
        )

        self.assertEqual(fallback_res["status"], OtpStatus.ACTIVE)
        self.assertEqual(fallback_res["otp_action_applied"], "REUSE")
        self.assertEqual(fallback_res["fallback_channel"], ChannelType.WHATSAPP)
        self.assertEqual(fallback_res["resend_count"], 1)

        otp_req.refresh_from_db()
        # Invariant 4: No expiration extension during REUSE
        self.assertEqual(otp_req.activated_at, original_activated_at)
        self.assertEqual(otp_req.expires_at, original_expires_at)
        # HMAC digest is untouched
        self.assertEqual(OtpService.hash_otp(raw_otp), otp_req.hashed_otp)

        # Invariant 5: Successful verification using original reused code
        verify_res = OtpService.verify_otp(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            candidate_code=raw_otp,
        )
        self.assertEqual(verify_res["status"], OtpStatus.VERIFIED)

        # Invariant 6: Cryptographic erasure of transient material
        otp_req.refresh_from_db()
        self.assertIsNone(otp_req.encrypted_otp_material)

    def test_secure_reuse_fails_closed_if_ciphertext_is_corrupted(self):
        """
        Validates cryptographic integrity: Tampering with encrypted envelope
        causes AES-256-GCM authentication failure, failing closed.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.fallback_otp_action = "REUSE"
        policy.save()

        recipient = "+919876500555"
        otp_req, raw_otp, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Tamper with encrypted bytes
        corrupted_bytes = bytearray(otp_req.encrypted_otp_material)
        corrupted_bytes[-5] ^= 0xFF
        otp_req.encrypted_otp_material = bytes(corrupted_bytes)
        otp_req.save(update_fields=["encrypted_otp_material"])
        DeliveryAttempt.objects.filter(otp_request=otp_req).update(
            submitted_at=timezone.now() - timedelta(seconds=70)
        )

        with self.assertRaises(ValidationException) as ctx:
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.WHATSAPP,
                otp_action=FallbackAction.REUSE,
            )
        self.assertIn("Cryptographic recovery of OTP code failed", str(ctx.exception.detail))

    def test_resend_limit_exhaustion_blocks_further_fallbacks(self):
        """
        Validates that fallback/resend operations beyond policy.resend_limit
        are strictly rejected.
        """
        policy = OtpService.get_or_create_default_policy(self.tenant)
        policy.resend_limit = 2
        policy.fallback_otp_action = "REGENERATE"
        policy.save()

        recipient = "+919876500666"
        otp_req, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant,
            application=self.app,
            recipient=recipient,
            channel=ChannelType.SMS,
        )

        # Fallback 1: succeeds (resend_count = 1)
        DeliveryAttempt.objects.filter(otp_request=otp_req).update(
            submitted_at=timezone.now() - timedelta(seconds=70)
        )
        ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            target_channel=ChannelType.WHATSAPP,
            otp_action=FallbackAction.REGENERATE,
        )

        # Fallback 2: succeeds (resend_count = 2)
        otp_req.refresh_from_db()
        DeliveryAttempt.objects.filter(otp_request=otp_req).update(
            submitted_at=timezone.now() - timedelta(seconds=70)
        )
        ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp_req.id),
            target_channel=ChannelType.VOICE,
            otp_action=FallbackAction.REGENERATE,
        )

        # Fallback 3: rejected because resend_limit (2) reached
        otp_req.refresh_from_db()
        DeliveryAttempt.objects.filter(otp_request=otp_req).update(
            submitted_at=timezone.now() - timedelta(seconds=70)
        )

        with self.assertRaises(ValidationException) as ctx:
            ChannelFallbackService.trigger_fallback(
                tenant=self.tenant,
                request_id=str(otp_req.id),
                target_channel=ChannelType.SMS,
                otp_action=FallbackAction.REGENERATE,
            )
        self.assertIn("Maximum allowed resend/fallback operations (2) exceeded", str(ctx.exception.detail))

    # =========================================================================
    # 6. Policy Management REST API (GET, PUT, PATCH) & Audit Logging
    # =========================================================================

    def test_policy_api_get_returns_policy_and_platform_bounds(self):
        """
        GET /api/v1/otp/policy/ returns the tenant's active policy and platform limits.
        """
        self.client.credentials(HTTP_X_API_KEY=self.raw_api_key)
        response = self.client.get("/api/v1/otp/policy/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("platform_bounds", data)
        self.assertEqual(data["platform_bounds"]["otp_length"], [4, 6, 8])
        self.assertEqual(data["data"]["otp_length"], 6)
        self.assertEqual(data["data"]["version"], 1)

    def test_policy_api_put_and_patch_update_settings_and_emit_audit_log(self):
        """
        PUT/PATCH /api/v1/otp/policy/ updates settings, increments policy version,
        and records an immutable AuditLog entry.
        """
        self.client.credentials(HTTP_X_API_KEY=self.raw_api_key)

        # Initial version: 1
        initial_log_count = AuditLog.objects.filter(tenant=self.tenant).count()

        # PATCH update
        patch_payload = {
            "otp_length": 8,
            "ttl_seconds": 180,
            "max_attempts": 5,
            "cooldown_seconds": 45,
            "resend_limit": 4,
            "fallback_otp_action": "REUSE",
        }
        patch_resp = self.client.patch("/api/v1/otp/policy/", patch_payload, format="json")
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        patch_data = patch_resp.json()["data"]

        self.assertEqual(patch_data["otp_length"], 8)
        self.assertEqual(patch_data["ttl_seconds"], 180)
        self.assertEqual(patch_data["max_attempts"], 5)
        self.assertEqual(patch_data["cooldown_seconds"], 45)
        self.assertEqual(patch_data["resend_limit"], 4)
        self.assertEqual(patch_data["fallback_otp_action"], "REUSE")
        self.assertEqual(patch_data["version"], 2)

        # Audit log verification
        new_logs = AuditLog.objects.filter(
            tenant=self.tenant,
            action=AuditAction.POLICY_UPDATED,
        )
        self.assertEqual(new_logs.count(), initial_log_count + 1)
        latest_log = new_logs.first()
        self.assertEqual(latest_log.resource_type, "OtpPolicy")
        self.assertEqual(latest_log.details["old_version"], 1)
        self.assertEqual(latest_log.details["new_version"], 2)
        self.assertIn("otp_length", latest_log.details["changed_fields"])

    def test_policy_api_rejects_out_of_bounds_values(self):
        """
        PUT/PATCH /api/v1/otp/policy/ rejects values violating platform constraints (400 Bad Request).
        """
        self.client.credentials(HTTP_X_API_KEY=self.raw_api_key)

        # 4-digit code with >5 attempts
        bad_payload = {
            "otp_length": 4,
            "max_attempts": 7,
        }
        resp = self.client.patch("/api/v1/otp/policy/", bad_payload, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

        # TTL below 30s
        bad_ttl = {"ttl_seconds": 15}
        resp = self.client.patch("/api/v1/otp/policy/", bad_ttl, format="json")
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_multi_tenant_policy_isolation(self):
        """
        Verifies that Tenant 2 cannot access or mutate Tenant 1's OTP policy.
        """
        # Tenant 1 updates policy
        self.client.credentials(HTTP_X_API_KEY=self.raw_api_key)
        self.client.patch("/api/v1/otp/policy/", {"otp_length": 8}, format="json")

        # Tenant 2 retrieves policy: must see own default policy (6 digits, version 1)
        self.client.credentials(HTTP_X_API_KEY=self.raw_api_key2)
        resp2 = self.client.get("/api/v1/otp/policy/")
        self.assertEqual(resp2.status_code, status.HTTP_200_OK)
        data2 = resp2.json()["data"]

        self.assertEqual(data2["otp_length"], 6)
        self.assertEqual(data2["version"], 1)
        self.assertNotEqual(data2["id"], str(OtpService.get_or_create_default_policy(self.tenant).id))

    # =========================================================================
    # 7. Encryption Key Management, Production Enforcement & Key Rotation
    # =========================================================================

    @override_settings(DEBUG=False, OTP_ENCRYPTION_KEY=None, OTP_ENCRYPTION_KEYS={})
    def test_production_mode_requires_explicit_encryption_key(self):
        """
        In production mode (DEBUG=False), missing OTP_ENCRYPTION_KEY / OTP_ENCRYPTION_KEYS
        must raise ImproperlyConfigured and fail closed.
        """
        with self.assertRaises(ImproperlyConfigured):
            get_key_ring()

    def test_key_rotation_multi_version_support(self):
        """
        Verifies that multiple keys can be active in the key ring, allowing decryption
        of older key versions during key rotation without invalidating active sessions.
        """
        key_v1 = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
        key_v2 = "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210"

        # 1. Encrypt with version 1
        with override_settings(OTP_ACTIVE_KEY_VERSION=1, OTP_ENCRYPTION_KEYS={1: key_v1, 2: key_v2}):
            encrypted_v1 = encrypt_otp_code("123456", str(self.tenant.id), "req-v1")
            self.assertEqual(encrypted_v1[0], 1)
            decrypted = decrypt_otp_code(encrypted_v1, str(self.tenant.id), "req-v1")
            self.assertEqual(decrypted, "123456")

        # 2. Rotate to version 2: new encryption uses v2, but v1 ciphertext still decrypts cleanly
        with override_settings(OTP_ACTIVE_KEY_VERSION=2, OTP_ENCRYPTION_KEYS={1: key_v1, 2: key_v2}):
            encrypted_v2 = encrypt_otp_code("654321", str(self.tenant.id), "req-v2")
            self.assertEqual(encrypted_v2[0], 2)

            # Historical v1 decrypts cleanly
            self.assertEqual(decrypt_otp_code(encrypted_v1, str(self.tenant.id), "req-v1"), "123456")
            # New v2 decrypts cleanly
            self.assertEqual(decrypt_otp_code(encrypted_v2, str(self.tenant.id), "req-v2"), "654321")

        # 3. Retired key version 1 removed from ring: fails closed with ValidationException
        with override_settings(OTP_ACTIVE_KEY_VERSION=2, OTP_ENCRYPTION_KEYS={2: key_v2}):
            with self.assertRaises(ValidationException) as ctx:
                decrypt_otp_code(encrypted_v1, str(self.tenant.id), "req-v1")
            self.assertIn("Unsupported or retired OTP encryption key version 1", str(ctx.exception))

    # =========================================================================
    # 8. PostgreSQL Concurrency & Rate Limit Synchronization Lock
    # =========================================================================

    def test_concurrent_recipient_cooldown_and_rate_limit_lock(self):
        """
        Concurrency Test:
        Verifies that concurrent requests targeting the same recipient cannot bypass
        cooldown or sliding-window limits. Exactly one request succeeds; subsequent
        requests in the cooldown window fail with RecipientCooldownException.
        """
        if connection.vendor != "postgresql":
            self.skipTest("Concurrent multi-connection locking test is exclusively supported under PostgreSQL.")

        results = []
        errors = []

        def submit_request(idx):
            connection.close()  # Independent database connection per thread
            try:
                otp_req, raw_code, is_dup = OtpService.create_and_dispatch_otp(
                    tenant=self.tenant,
                    application=self.app,
                    recipient="+919876543219",
                    channel=ChannelType.SMS,
                )
                results.append((idx, otp_req.id))
            except Exception as e:
                errors.append((idx, type(e).__name__, str(e)))
            finally:
                connection.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(submit_request, i) for i in range(4)]
            concurrent.futures.wait(futures)

        # Invariant: Exactly 1 succeeds, other 3 fail due to cooldown lock serialization
        self.assertEqual(len(results), 1)
        self.assertEqual(len(errors), 3)
        for err in errors:
            self.assertEqual(err[1], "RecipientCooldownException")

    # =========================================================================
    # 9. Fallback Provider Failure Semantics (ACCEPTED, REJECTED, UNKNOWN)
    # =========================================================================

    def test_fallback_provider_outcome_semantics_accepted_rejected_unknown(self):
        """
        Verifies fallback lifecycle across provider outcomes:
        - ACCEPTED: delivery attempt ACCEPTED, OTP ACTIVE, reservation captured.
        - REJECTED: delivery attempt REJECTED, OTP REJECTED, reservation released.
        - UNKNOWN: delivery attempt UNKNOWN, OTP RECONCILIATION_REQUIRED, reservation held.
        """
        class StubAdapter:
            def __init__(self, outcome, error_code="", ref="REF-123"):
                self.outcome = outcome
                self.error_code = error_code
                self.ref = ref

            def submit_message(self, recipient, message_text, correlation_id, metadata=None):
                from apps.providers.adapters.base import ProviderSubmissionResult
                return ProviderSubmissionResult(
                    outcome=self.outcome,
                    provider_reference_id=self.ref,
                    error_code=self.error_code,
                    raw_response_redacted={"mock": True},
                )

        from apps.providers.adapters.base import ProviderOutcome

        # 1. Test ACCEPTED
        otp1, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant, application=self.app, recipient="+919999900001", channel=ChannelType.SMS
        )
        DeliveryAttempt.objects.filter(otp_request=otp1).update(submitted_at=timezone.now() - timedelta(seconds=70))
        res_accepted = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp1.id),
            target_channel=ChannelType.SMS,
            otp_action=FallbackAction.REGENERATE,
            provider_adapter=StubAdapter(ProviderOutcome.ACCEPTED),
        )
        self.assertEqual(res_accepted["status"], OtpStatus.ACTIVE)
        otp1.refresh_from_db()
        self.assertEqual(otp1.status, OtpStatus.ACTIVE)

        # 2. Test REJECTED (still captures/deducts fallback fee)
        otp2, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant, application=self.app, recipient="+919999900002", channel=ChannelType.SMS
        )
        DeliveryAttempt.objects.filter(otp_request=otp2).update(submitted_at=timezone.now() - timedelta(seconds=70))
        res_rejected = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp2.id),
            target_channel=ChannelType.SMS,
            otp_action=FallbackAction.REGENERATE,
            provider_adapter=StubAdapter(ProviderOutcome.REJECTED, error_code="CARRIER_TIMEOUT"),
        )
        self.assertEqual(res_rejected["status"], OtpStatus.REJECTED)
        otp2.refresh_from_db()
        self.assertEqual(otp2.status, OtpStatus.REJECTED)
        from apps.wallet.models import TransactionType, WalletTransaction
        self.assertTrue(
            WalletTransaction.objects.filter(
                tenant=self.tenant,
                transaction_type=TransactionType.CAPTURE,
                reference_id__startswith=f"{otp2.id}:fallback:",
            ).exists()
        )

        # 3. Test UNKNOWN
        otp3, _, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant, application=self.app, recipient="+919999900003", channel=ChannelType.SMS
        )
        DeliveryAttempt.objects.filter(otp_request=otp3).update(submitted_at=timezone.now() - timedelta(seconds=70))
        res_unknown = ChannelFallbackService.trigger_fallback(
            tenant=self.tenant,
            request_id=str(otp3.id),
            target_channel=ChannelType.SMS,
            otp_action=FallbackAction.REGENERATE,
            provider_adapter=StubAdapter(ProviderOutcome.UNKNOWN, error_code="NETWORK_ERROR"),
        )
        self.assertEqual(res_unknown["status"], OtpStatus.RECONCILIATION_REQUIRED)
        otp3.refresh_from_db()
        self.assertEqual(otp3.status, OtpStatus.RECONCILIATION_REQUIRED)
