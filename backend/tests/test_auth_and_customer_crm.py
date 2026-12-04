import pytest
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.pricing.models import BillingUnit, ChannelType, ServicePrice
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService


@pytest.mark.django_db
class TestAuthAndCustomerCRM(TestCase):
    def setUp(self):
        self.client = APIClient()

        # 1. Super Admin (Single Admin)
        self.admin_user = User.objects.filter(role=UserRole.SUPER_ADMIN).first()
        if not self.admin_user:
            self.admin_user = User.objects.create_superuser(
                email="info@smsindiahub.in",
                password="Admin@123456",
                first_name="Super",
                last_name="Admin",
            )
        else:
            self.admin_user.set_password("Admin@123456")
            self.admin_user.save()

        # 2. Customer Tenant & User
        self.customer_tenant, _ = Tenant.objects.get_or_create(
            slug="cloud-wireless-tech-test",
            defaults={
                "name": "Cloud Wireless Tech Test",
                "company_name": "Cloud Wireless Technologies",
                "contact_email": "developer@smsindiahub.in",
                "contact_phone": "+919876543210",
                "tenant_type": TenantType.CUSTOMER,
                "is_active": True,
            },
        )
        self.customer_user = User.objects.filter(email="developer@smsindiahub.in").first()
        if not self.customer_user:
            self.customer_user = User.objects.create_user(
                email="developer@smsindiahub.in",
                password="Customer@123456",
                first_name="Dev",
                last_name="User",
                role=UserRole.CUSTOMER,
                tenant=self.customer_tenant,
            )
        else:
            self.customer_user.set_password("Customer@123456")
            self.customer_user.tenant = self.customer_tenant
            self.customer_user.save()

        WalletService.get_or_create_wallet(self.customer_tenant)

        # 3. Seed Platform Default Pricing
        for ch, p, s in [("SMS", 12, 18), ("WHATSAPP", 70, 90), ("VOICE", 25, 35), ("EMAIL", 3, 6), ("MISSED_CALL", 10, 15)]:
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

    def test_admin_and_customer_login(self):
        today_local = timezone.localdate()
        valid_date_sum = str(today_local.day + today_local.month)

        # 1. Admin Login without date validation blocked, with valid dd+mm succeeds
        res_admin_missing_date = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "info@smsindiahub.in", "password": "Admin@123456"},
            format="json",
        )
        self.assertEqual(res_admin_missing_date.status_code, 400)

        res_admin = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "info@smsindiahub.in", "password": "Admin@123456", "date_validation": valid_date_sum},
            format="json",
        )
        self.assertEqual(res_admin.status_code, 200)
        self.assertEqual(res_admin.data["data"]["user"]["role"], "SUPER_ADMIN")
        self.assertTrue(res_admin.data["data"]["user"]["is_super_admin"])

        # 2. Customer Login
        res_cust = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "developer@smsindiahub.in", "password": "Customer@123456"},
            format="json",
        )
        self.assertEqual(res_cust.status_code, 200)
        self.assertEqual(res_cust.data["data"]["user"]["role"], "CUSTOMER")
        self.assertEqual(res_cust.data["data"]["tenant"]["name"], self.customer_tenant.name)

        # 3. Invalid credentials
        res_bad = self.client.post(
            "/api/v1/accounts/login/",
            {"email": "info@smsindiahub.in", "password": "WrongPassword", "date_validation": valid_date_sum},
            format="json",
        )
        self.assertEqual(res_bad.status_code, 401)

    def test_admin_customer_creation_and_listing(self):
        self.client.force_authenticate(user=self.admin_user)
        # Admin creates a new customer
        post_data = {
            "company_name": "Apex Fintech Solutions",
            "contact_person": "Rohan Sharma",
            "email": "rohan@apexfintech.in",
            "phone": "+919812401928",
            "password": "Password@123",
            "initial_balance_inr": 500,
            "gst_number": "27AABCS1429B1Z1",
            "billing_address": "BKC, Mumbai, MH",
        }
        res_create = self.client.post(
            "/api/v1/admin/customers/",
            post_data,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(res_create.status_code, 201)
        created_id = res_create.data["data"]["id"]

        # Admin lists all customers
        res_list = self.client.get("/api/v1/admin/customers/", HTTP_X_ADMIN_ACTION="admin-dashboard")
        self.assertEqual(res_list.status_code, 200)
        customer_ids = [c["id"] for c in res_list.data["data"]]
        self.assertIn(created_id, customer_ids)

        # Admin opens customer details by clicking
        res_detail = self.client.get(f"/api/v1/admin/customers/{created_id}/", HTTP_X_ADMIN_ACTION="admin-dashboard")
        self.assertEqual(res_detail.status_code, 200)
        self.assertEqual(res_detail.data["data"]["company_name"], "Apex Fintech Solutions")
        self.assertEqual(res_detail.data["data"]["email"], "rohan@apexfintech.in")
        self.assertEqual(res_detail.data["data"]["wallet"]["balance_inr"], "500.00")

    def test_admin_sets_custom_pricing_and_customer_sees_it(self):
        tenant_id = str(self.customer_tenant.id)

        # Unauthenticated caller cannot enumerate tenant pricing via X-Tenant-Id
        res_anon = self.client.get(
            "/api/v1/pricing/rates/",
            HTTP_X_TENANT_ID=tenant_id,
        )
        self.assertIn(res_anon.status_code, (401, 403))

        # 1. Authenticated customer checks their rates before custom price: platform defaults
        self.client.force_authenticate(user=self.customer_user)
        res_rates_before = self.client.get("/api/v1/pricing/rates/")
        self.assertEqual(res_rates_before.status_code, 200)
        sms_rate_before = next(r for r in res_rates_before.data["data"]["rates"] if r["channel"] == "SMS")
        self.assertEqual(sms_rate_before["selling_price_paise"], 18)
        self.assertFalse(sms_rate_before["is_custom"])

        # 2. Super Admin sets custom price for this customer: SMS = Rs 0.22 (22 paise), WhatsApp = Rs 0.95 (95 paise)
        self.client.force_authenticate(user=self.admin_user)
        res_set_pricing = self.client.post(
            f"/api/v1/admin/customers/{tenant_id}/pricing/",
            {
                "rates": [
                    {"channel": "SMS", "selling_price_inr": 0.22},
                    {"channel": "WHATSAPP", "selling_price_inr": 0.95},
                ]
            },
            format="json",
        )
        self.assertEqual(res_set_pricing.status_code, 200)

        # 3. Authenticated customer checks their rates now: should show custom price!
        self.client.force_authenticate(user=self.customer_user)
        res_rates_after = self.client.get("/api/v1/pricing/rates/")
        self.assertEqual(res_rates_after.status_code, 200)
        sms_rate_after = next(r for r in res_rates_after.data["data"]["rates"] if r["channel"] == "SMS")
        wa_rate_after = next(r for r in res_rates_after.data["data"]["rates"] if r["channel"] == "WHATSAPP")

        self.assertEqual(sms_rate_after["selling_price_paise"], 22)
        self.assertEqual(sms_rate_after["selling_price_inr"], "0.22")
        self.assertTrue(sms_rate_after["is_custom"])

        self.assertEqual(wa_rate_after["selling_price_paise"], 95)
        self.assertEqual(wa_rate_after["selling_price_inr"], "0.95")
        self.assertTrue(wa_rate_after["is_custom"])

    def test_admin_wallet_adjustment_credit_and_debit(self):
        self.client.force_authenticate(user=self.admin_user)
        tenant_id = str(self.customer_tenant.id)

        # Admin credits Rs 250
        res_credit = self.client.post(
            f"/api/v1/admin/customers/{tenant_id}/wallet-adjustment/",
            {"action": "CREDIT", "amount_inr": 250, "reason": "Bonus promotional credit"},
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(res_credit.status_code, 200)

        # Admin debits Rs 50
        res_debit = self.client.post(
            f"/api/v1/admin/customers/{tenant_id}/wallet-adjustment/",
            {"action": "DEBIT", "amount_inr": 50, "reason": "Service fee correction"},
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(res_debit.status_code, 200)
