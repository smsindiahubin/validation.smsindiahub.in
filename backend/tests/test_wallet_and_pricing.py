import concurrent.futures
import uuid
import pytest
from django.core.exceptions import ValidationError
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey
from apps.applications.models import Application
from apps.pricing.models import (
    AppliedPriceSnapshot,
    BillingUnit,
    ChannelType,
    ResolutionTier,
    ServicePrice,
)
from apps.pricing.services import PricingService
from apps.tenants.models import Tenant, TenantType
from apps.wallet.models import (
    PaymentMode,
    RechargeRequest,
    RechargeStatus,
    TransactionType,
    Wallet,
    WalletTransaction,
)
from apps.wallet.services import WalletService
from common.exceptions import (
    DuplicateTransactionException,
    InsufficientBalanceException,
    InvalidTransactionStateException,
    PriceNotConfiguredException,
)


@pytest.mark.django_db(transaction=True)
class TestWalletAndPricing(TransactionTestCase):
    """
    Validation test suite for Sprint 2:
    - ACID wallet mutations and append-only ledger
    - Concurrency and non-negative balance guarantees
    - Multi-tier pricing resolution and immutable snapshots
    - Manual recharge workflow and duplicate-credit prevention
    - Reconciliation engine detecting ledger discrepancies
    - Public REST API endpoints
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()

        # Create Platform Super Admin
        self.superadmin = User.objects.create_user(
            email="superadmin@smsindiahub.in",
            password="SecureAdminPassword2026!",
            role=UserRole.SUPER_ADMIN,
        )

        # Create Reseller Tenant
        self.reseller_tenant = Tenant.objects.create(
            name="Alpha Reseller Corp",
            tenant_type=TenantType.RESELLER,
        )
        self.reseller_user = User.objects.create_user(
            email="owner@alphareseller.com",
            password="ResellerPassword2026!",
            role=UserRole.RESELLER,
            tenant=self.reseller_tenant,
        )

        # Create Customer Tenant under Reseller
        self.customer_tenant = Tenant.objects.create(
            name="Beta FinTech Ltd",
            tenant_type=TenantType.CUSTOMER,
            parent_reseller=self.reseller_tenant,
        )
        self.customer_user = User.objects.create_user(
            email="dev@betafintech.com",
            password="CustomerPassword2026!",
            role=UserRole.CUSTOMER,
            tenant=self.customer_tenant,
        )

        # Customer Application & API Key
        self.app = Application.objects.create(
            tenant=self.customer_tenant,
            name="Beta Auth Service",
        )
        self.api_key_obj, self.raw_api_key = ApiKey.generate(
            tenant=self.customer_tenant,
            application=self.app,
            name="Production Key",
        )

        # Initialize Wallet
        self.wallet = WalletService.get_or_create_wallet(self.customer_tenant)

    # -------------------------------------------------------------------------
    # 1. Concurrency and Non-Negative Balance
    # -------------------------------------------------------------------------
    def test_concurrent_reservations_cannot_overspend(self):
        """
        Critical invariant: 10 concurrent reservation attempts against a wallet
        with balance for only 2 attempts.
        Exactly 2 must succeed; exactly 8 must fail.
        Available balance must never drop below 0.
        """
        # Seed balance: 500 paise (5.00 INR)
        WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=500,
            reference_id="SEED_500",
            actor=self.superadmin,
        )

        attempt_cost = 200  # 2.00 INR per attempt
        num_threads = 10
        success_count = 0
        insufficient_count = 0

        def try_reserve(idx):
            from django.db import connection
            ref_id = f"ATTEMPT_CONCURRENT_{idx}"
            try:
                WalletService.reserve_funds(
                    tenant=self.customer_tenant,
                    amount_paise=attempt_cost,
                    reference_id=ref_id,
                )
                return True
            except InsufficientBalanceException:
                return False
            finally:
                connection.close()

        from django.db import connection

        if connection.vendor == "sqlite":
            # SQLite in-memory test databases do not support concurrent multi-threaded writes
            for i in range(num_threads):
                if try_reserve(i):
                    success_count += 1
                else:
                    insufficient_count += 1
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(try_reserve, i) for i in range(num_threads)]
                for future in concurrent.futures.as_completed(futures):
                    if future.result():
                        success_count += 1
                    else:
                        insufficient_count += 1

        self.wallet.refresh_from_db()
        self.assertEqual(success_count, 2, "Exactly 2 reservations should succeed (2 * 200 = 400p).")
        self.assertEqual(insufficient_count, 8, "Exactly 8 reservations should be rejected.")
        self.assertEqual(self.wallet.reserved_paise, 400)
        self.assertEqual(self.wallet.balance_paise, 500)
        self.assertEqual(self.wallet.available_paise, 100)
        self.assertGreaterEqual(self.wallet.available_paise, 0, "Available balance must never be negative.")

    # -------------------------------------------------------------------------
    # 2. Lifecycle: Reserve -> Capture -> Release
    # -------------------------------------------------------------------------
    def test_full_reserve_capture_lifecycle(self):
        """
        Verifies correct balance and reserved funds transitions through Reserve -> Capture.
        """
        # Initial Credit: 1,000 paise (10.00 INR)
        WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=1000,
            reference_id="SEED_1000",
            actor=self.superadmin,
        )

        ref_id = "ATTEMPT_LIFECYCLE_1"
        # 1. Reserve 18 paise
        res_tx = WalletService.reserve_funds(
            tenant=self.customer_tenant,
            amount_paise=18,
            reference_id=ref_id,
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance_paise, 1000)
        self.assertEqual(self.wallet.reserved_paise, 18)
        self.assertEqual(self.wallet.available_paise, 982)
        self.assertEqual(res_tx.transaction_type, TransactionType.RESERVATION)

        # 2. Duplicate reservation must fail
        with self.assertRaises(DuplicateTransactionException):
            WalletService.reserve_funds(
                tenant=self.customer_tenant,
                amount_paise=18,
                reference_id=ref_id,
            )

        # 3. Capture 18 paise
        cap_tx = WalletService.capture_reservation(
            tenant=self.customer_tenant,
            amount_paise=18,
            reference_id=ref_id,
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance_paise, 982)
        self.assertEqual(self.wallet.reserved_paise, 0)
        self.assertEqual(self.wallet.available_paise, 982)
        self.assertEqual(cap_tx.transaction_type, TransactionType.CAPTURE)

        # 4. Duplicate capture must fail
        with self.assertRaises(DuplicateTransactionException):
            WalletService.capture_reservation(
                tenant=self.customer_tenant,
                amount_paise=18,
                reference_id=ref_id,
            )

        # 5. Cannot release an already captured reservation
        with self.assertRaises(InvalidTransactionStateException):
            WalletService.release_reservation(
                tenant=self.customer_tenant,
                amount_paise=18,
                reference_id=ref_id,
            )

    def test_reserve_release_lifecycle(self):
        """
        Verifies correct balance and reserved funds transitions through Reserve -> Release (e.g. rejection).
        """
        WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=1000,
            reference_id="SEED_RELEASE_TEST",
            actor=self.superadmin,
        )

        ref_id = "ATTEMPT_REJECT_1"
        WalletService.reserve_funds(
            tenant=self.customer_tenant,
            amount_paise=18,
            reference_id=ref_id,
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.reserved_paise, 18)

        # Release
        rel_tx = WalletService.release_reservation(
            tenant=self.customer_tenant,
            amount_paise=18,
            reference_id=ref_id,
        )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance_paise, 1000)
        self.assertEqual(self.wallet.reserved_paise, 0)
        self.assertEqual(self.wallet.available_paise, 1000)
        self.assertEqual(rel_tx.transaction_type, TransactionType.RELEASE)

        # Duplicate release must fail
        with self.assertRaises(DuplicateTransactionException):
            WalletService.release_reservation(
                tenant=self.customer_tenant,
                amount_paise=18,
                reference_id=ref_id,
            )

    # -------------------------------------------------------------------------
    # 3. Immutable Ledger Invariants
    # -------------------------------------------------------------------------
    def test_ledger_transactions_are_strictly_immutable(self):
        """
        Verifies that WalletTransaction records cannot be edited or deleted once created.
        """
        tx = WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=5000,
            reference_id="IMMUTABLE_TEST_TX",
            actor=self.superadmin,
        )

        # Editing must raise ValidationError
        tx.amount_paise = 9999
        with self.assertRaises(ValidationError):
            tx.save()

        # Deleting must raise ValidationError
        with self.assertRaises(ValidationError):
            tx.delete()

    # -------------------------------------------------------------------------
    # 4. Manual Recharge Workflow & Idempotency
    # -------------------------------------------------------------------------
    def test_manual_recharge_flow_and_duplicate_prevention(self):
        """
        Verifies customer submission, admin approval, and ensures double approval cannot credit twice.
        """
        utr = "BANKUTR20261124XYZ"
        recharge = RechargeRequest.objects.create(
            tenant=self.customer_tenant,
            amount_paise=50000,  # 500 INR
            payment_reference_utr=utr,
            payment_mode=PaymentMode.UPI,
            requested_by=self.customer_user,
        )
        self.assertEqual(recharge.status, RechargeStatus.PENDING)

        # Duplicate UTR submission must fail at database level
        with self.assertRaises(Exception):
            RechargeRequest.objects.create(
                tenant=self.customer_tenant,
                amount_paise=50000,
                payment_reference_utr=utr,
                payment_mode=PaymentMode.UPI,
                requested_by=self.customer_user,
            )

        # Admin approves
        approved_req = WalletService.approve_recharge(
            recharge_id=recharge.id,
            admin_user=self.superadmin,
            review_notes="Verified against bank ledger statement.",
        )
        self.assertEqual(approved_req.status, RechargeStatus.APPROVED)
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance_paise, 50000)
        self.assertEqual(self.wallet.available_paise, 50000)

        # Duplicate approval must fail and NOT double-credit
        with self.assertRaises(InvalidTransactionStateException):
            WalletService.approve_recharge(
                recharge_id=recharge.id,
                admin_user=self.superadmin,
            )
        self.wallet.refresh_from_db()
        self.assertEqual(self.wallet.balance_paise, 50000, "Wallet must not receive duplicate credit.")

    # -------------------------------------------------------------------------
    # 5. Normalized Pricing Hierarchy
    # -------------------------------------------------------------------------
    def test_pricing_hierarchy_resolution(self):
        """
        Tests hierarchy: Customer override -> Reseller rate -> Platform default.
        """
        now = timezone.now()

        # 1. Platform default: SMS = 18 paise
        ServicePrice.objects.create(
            tenant=None,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=18,
            effective_from=now,
        )

        # Standalone tenant without reseller or override gets platform default
        standalone_tenant = Tenant.objects.create(name="Standalone Tenant", tenant_type=TenantType.CUSTOMER)
        price_standalone = PricingService.resolve_price(standalone_tenant, channel=ChannelType.SMS)
        self.assertEqual(price_standalone.selling_price_paise, 18)

        # 2. Reseller rate: SMS = 16 paise
        ServicePrice.objects.create(
            tenant=self.reseller_tenant,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=16,
            effective_from=now,
        )

        # Beta FinTech (customer under Alpha Reseller) now resolves to 16 paise
        price_reseller_cust = PricingService.resolve_price(self.customer_tenant, channel=ChannelType.SMS)
        self.assertEqual(price_reseller_cust.selling_price_paise, 16)

        # 3. Customer specific override: SMS = 14 paise
        ServicePrice.objects.create(
            tenant=self.customer_tenant,
            channel=ChannelType.SMS,
            route="DEFAULT",
            purchase_price_paise=12,
            selling_price_paise=14,
            effective_from=now,
        )

        # Beta FinTech now resolves to its own override (14 paise)
        price_override = PricingService.resolve_price(self.customer_tenant, channel=ChannelType.SMS)
        self.assertEqual(price_override.selling_price_paise, 14)

        # 4. Snapshot creation and immutability
        snapshot = PricingService.create_snapshot(self.customer_tenant, channel=ChannelType.SMS)
        self.assertEqual(snapshot.selling_price_paise, 14)
        self.assertEqual(snapshot.resolution_tier, ResolutionTier.CUSTOMER_OVERRIDE)

        # Snapshot cannot be modified
        snapshot.selling_price_paise = 99
        with self.assertRaises(ValidationError):
            snapshot.save()

    # -------------------------------------------------------------------------
    # 6. Wallet Reconciliation Engine
    # -------------------------------------------------------------------------
    def test_reconciliation_detects_injected_discrepancy(self):
        """
        Ensures audit reconciliation matches ledger to wallet projections and detects tampering.
        """
        # Execute normal flow
        WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=1000,
            reference_id="REC_CREDIT_1",
            actor=self.superadmin,
        )
        WalletService.reserve_funds(
            tenant=self.customer_tenant,
            amount_paise=50,
            reference_id="REC_ATTEMPT_1",
        )
        WalletService.capture_reservation(
            tenant=self.customer_tenant,
            amount_paise=50,
            reference_id="REC_ATTEMPT_1",
        )

        # Check clean reconciliation
        audit = WalletService.reconcile_wallet(self.customer_tenant)
        self.assertTrue(audit["is_valid"])
        self.assertEqual(audit["balance_discrepancy_paise"], 0)
        self.assertEqual(audit["reserved_discrepancy_paise"], 0)

        # Inject an unauthorized manual alteration directly to wallet balance
        Wallet.objects.filter(tenant=self.customer_tenant).update(balance_paise=99999)

        # Audit must detect discrepancy!
        tampered_audit = WalletService.reconcile_wallet(self.customer_tenant)
        self.assertFalse(tampered_audit["is_valid"])
        self.assertNotEqual(tampered_audit["balance_discrepancy_paise"], 0)
        self.assertEqual(tampered_audit["expected_balance_paise"], 950)
        self.assertEqual(tampered_audit["current_balance_paise"], 99999)

    # -------------------------------------------------------------------------
    # 7. Public API Endpoints
    # -------------------------------------------------------------------------
    def test_api_wallet_balance_and_transactions(self):
        """
        Tests GET /api/v1/wallet/balance/ and GET /api/v1/wallet/transactions/ with API key auth.
        """
        WalletService.credit_wallet(
            tenant=self.customer_tenant,
            amount_paise=25000,  # 250 INR
            reference_id="API_SEED_TX",
            actor=self.superadmin,
        )

        client = APIClient()
        # 1. Without auth -> 401 or 403
        res = client.get("/api/v1/wallet/balance/")
        self.assertIn(res.status_code, [401, 403])

        # 2. With API Key -> 200
        client.credentials(HTTP_X_API_KEY=self.raw_api_key)
        res = client.get("/api/v1/wallet/balance/")
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["balance_paise"], 25000)
        self.assertEqual(data["balance_inr"], "250.00")
        self.assertEqual(data["available_inr"], "250.00")

        # 3. Read Transactions -> 200
        res = client.get("/api/v1/wallet/transactions/")
        self.assertEqual(res.status_code, 200)
        tx_data = res.json()["data"]
        self.assertEqual(tx_data["count"], 1)
        self.assertEqual(tx_data["transactions"][0]["reference_id"], "API_SEED_TX")

    def test_api_recharge_request_submission(self):
        """
        Tests POST /api/v1/wallet/recharge-requests/ with bank UTR.
        """
        client = APIClient()
        client.credentials(HTTP_X_API_KEY=self.raw_api_key)

        payload = {
            "amount_inr": "500.00",
            "payment_reference_utr": "APIUTR987654321",
            "payment_mode": "UPI",
        }
        res = client.post("/api/v1/wallet/recharge-requests/", payload, format="json")
        self.assertEqual(res.status_code, 201)
        data = res.json()["data"]
        self.assertEqual(data["amount_paise"], 50000)
        self.assertEqual(data["payment_reference_utr"], "APIUTR987654321")
        self.assertEqual(data["status"], "PENDING")
