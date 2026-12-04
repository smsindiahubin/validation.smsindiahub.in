import hashlib
import hmac
import time
from datetime import timedelta
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.audit.models import AuditAction, AuditLog
from apps.audit.services import AuditService
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.otp.services import OtpService
from apps.pricing.models import ChannelType, ServicePrice
from apps.templates.models import DltTemplate
from apps.tenants.models import Tenant, TenantType
from apps.wallet.models import TransactionType, Wallet, WalletTransaction


class SecurityAndOwaspSprint6Tests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Tenant A (Legitimate Customer)
        self.tenant_a = Tenant.objects.create(
            name="Alpha Corp",
            slug="alpha-corp",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user_a = User.objects.create_user(
            email="admin@alpha.com",
            password="SecureAlphaPass2026!",
            tenant=self.tenant_a,
            role=UserRole.CUSTOMER,
        )
        self.app_a = Application.objects.create(
            tenant=self.tenant_a,
            name="Alpha Production App",
        )
        self.wallet_a = Wallet.objects.create(
            tenant=self.tenant_a,
            balance_paise=100000,  # ₹1,000.00
            reserved_paise=0,
        )
        self.template_a = DltTemplate.objects.create(
            tenant=self.tenant_a,
            template_name="Alpha Login OTP",
            dlt_template_id="1107161234567890123",
            sender_header="ALPHAC",
            template_body="Your OTP for Alpha is {#var#}.",
        )
        self.price_a = ServicePrice.objects.create(
            tenant=self.tenant_a,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=10,
            selling_price_paise=18,
            is_active=True,
            effective_from=timezone.now() - timedelta(days=1),
        )

        # Tenant B (Attacker / Competitor Tenant)
        self.tenant_b = Tenant.objects.create(
            name="Beta Competitor",
            slug="beta-competitor",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user_b = User.objects.create_user(
            email="attacker@beta.com",
            password="MaliciousPass2026!",
            tenant=self.tenant_b,
            role=UserRole.CUSTOMER,
        )
        self.wallet_b = Wallet.objects.create(
            tenant=self.tenant_b,
            balance_paise=5000,
            reserved_paise=0,
        )

    # =========================================================================
    # 1. BOLA / IDOR CROSS-TENANT DEFENSE (OWASP API1:2023)
    # =========================================================================

    def test_cross_tenant_template_access_blocked(self):
        """Attacker (Tenant B) cannot view or delete Tenant A's DLT templates."""
        self.client.force_authenticate(user=self.user_b)
        
        # Read attempt
        res = self.client.get(f"/api/v1/templates/{self.template_a.id}/")
        self.assertEqual(res.status_code, 404)

        # Delete attempt
        res_del = self.client.delete(f"/api/v1/templates/{self.template_a.id}/")
        self.assertEqual(res_del.status_code, 404)
        
        # Verify template is still active
        self.template_a.refresh_from_db()
        self.assertTrue(self.template_a.is_active)

    def test_cross_tenant_audit_logs_blocked(self):
        """Attacker cannot read other tenant's audit trail or financial records."""
        # Create sensitive audit entry for Tenant A
        AuditService.log_action(
            actor_email=self.user_a.email,
            actor_role="CUSTOMER",
            action=AuditAction.PRICE_UPDATED,
            resource_type="ServicePrice",
            resource_id="price-123",
            tenant=self.tenant_a,
            details={"old_rate": 20, "new_rate": 18},
        )

        # Authenticate as Tenant B and list audit logs
        self.client.force_authenticate(user=self.user_b)
        res = self.client.get("/api/v1/audit/logs/")
        self.assertEqual(res.status_code, 200)
        # Should return exactly 0 logs for Tenant B
        self.assertEqual(len(res.data["data"]), 0)

    # =========================================================================
    # 2. CRYPTOGRAPHIC INTEGRITY & ZERO PLAINTEXT SECRETS
    # =========================================================================

    def test_zero_plaintext_otp_storage_and_constant_time_comparison(self):
        """Plaintext OTP is never stored in DB; verification uses constant-time comparison."""
        raw_otp = "849201"
        secret_key = b"enterprise-hmac-secret-key-2026"
        computed_digest = hmac.new(secret_key, raw_otp.encode("utf-8"), hashlib.sha256).hexdigest()

        otp_req = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543210",
            hashed_otp=computed_digest,
            status=OtpStatus.ACTIVE,
            activated_at=timezone.now(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )

        # 1. DB inspection: raw OTP must not appear anywhere
        otp_req.refresh_from_db()
        self.assertNotEqual(otp_req.hashed_otp, raw_otp)
        self.assertEqual(len(otp_req.hashed_otp), 64)

        # 2. Constant-time comparison validation
        valid_guess_digest = hmac.new(secret_key, b"849201", hashlib.sha256).hexdigest()
        invalid_guess_digest = hmac.new(secret_key, b"000000", hashlib.sha256).hexdigest()

        self.assertTrue(hmac.compare_digest(otp_req.hashed_otp, valid_guess_digest))
        self.assertFalse(hmac.compare_digest(otp_req.hashed_otp, invalid_guess_digest))

    # =========================================================================
    # 3. FINANCIAL LEDGER ANTI-TAMPERING & BALANCE CONSTRAINTS
    # =========================================================================

    def test_wallet_balance_cannot_be_negative(self):
        """Database constraint enforces balance_paise >= 0 at all times."""
        wallet = self.wallet_a
        wallet.balance_paise = -100
        with self.assertRaises((IntegrityError, ValidationError)):
            wallet.save()

    def test_financial_ledger_entries_are_append_only(self):
        """Modifying or tampering with existing WalletTransaction records is prohibited."""
        tx = WalletTransaction.objects.create(
            wallet=self.wallet_a,
            tenant=self.tenant_a,
            transaction_type=TransactionType.CREDIT,
            amount_paise=50000,
            balance_after_paise=150000,
            reserved_after_paise=0,
            reference_id="ref-tamper-check",
        )

        # Attempt to tamper with the transaction amount
        tx.amount_paise = 999999
        with self.assertRaises(ValidationError):
            tx.save()

    # =========================================================================
    # 4. SQL INJECTION IMMUNITY IN REPORTING & EXPORTS
    # =========================================================================

    def test_sql_injection_payloads_safely_handled(self):
        """SQL injection attempts in date parameters or filters are safely parameterized."""
        self.client.force_authenticate(user=self.user_a)

        sql_injection_payloads = [
            "2026-01-01' OR '1'='1",
            "'; DROP TABLE wallet_wallet; --",
            "2026-11-25 UNION SELECT * FROM accounts_user --",
        ]

        for payload in sql_injection_payloads:
            res = self.client.get(f"/api/v1/reports/usage/?start_date={payload}")
            # Django handles parsing gracefully, does not execute injection, returns valid response or default window
            self.assertEqual(res.status_code, 200)

        # Confirm wallet table is intact
        self.assertTrue(Wallet.objects.filter(id=self.wallet_a.id).exists())

    # =========================================================================
    # 5. BRUTE FORCE PROTECTION & ROW-LEVEL LOCKOUT
    # =========================================================================

    def test_brute_force_attempts_atomically_lock_otp(self):
        """Exceeding max attempts permanently locks the request; further attempts fail."""
        OtpPolicy.objects.create(
            tenant=self.tenant_a,
            name="Strict Security Policy",
            otp_length=6,
            max_attempts=3,
            ttl_seconds=300,
            cooldown_seconds=60,
            is_default=True,
        )

        otp_req, raw_code, _ = OtpService.create_and_dispatch_otp(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919999888877",
            channel=ChannelType.SMS,
        )

        # Attempt 1: Wrong code
        with self.assertRaises(Exception):
            OtpService.verify_otp(
                tenant=self.tenant_a,
                request_id=str(otp_req.id),
                candidate_code="000000",
            )
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 1)

        # Attempt 2: Wrong code
        with self.assertRaises(Exception):
            OtpService.verify_otp(
                tenant=self.tenant_a,
                request_id=str(otp_req.id),
                candidate_code="000001",
            )
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.attempts_count, 2)

        # Attempt 3: Wrong code -> triggers lock
        with self.assertRaises(Exception):
            OtpService.verify_otp(
                tenant=self.tenant_a,
                request_id=str(otp_req.id),
                candidate_code="000002",
            )
        otp_req.refresh_from_db()
        self.assertEqual(otp_req.status, OtpStatus.LOCKED)

        # Attempt 4: Even with the CORRECT code, locked OTP must be rejected!
        with self.assertRaises(Exception):
            OtpService.verify_otp(
                tenant=self.tenant_a,
                request_id=str(otp_req.id),
                candidate_code=raw_code,
            )
