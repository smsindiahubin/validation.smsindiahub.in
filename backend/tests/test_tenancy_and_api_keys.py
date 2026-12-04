import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.api_keys.models import ApiKey, ApiKeyEnvironment, ApiKeyScope, TenantIpRule
from apps.applications.models import Application
from apps.tenants.models import Tenant, TenantType


@pytest.fixture
def superadmin_user(db):
    return User.objects.create_superuser(
        email="superadmin@smsindiahub.in",
        password="SuperSecurePassword2026!",
        first_name="Super",
        last_name="Admin",
    )


@pytest.fixture
def reseller_tenant(db):
    return Tenant.objects.create(
        name="Apex Reseller Telecom",
        slug="apex-reseller",
        tenant_type=TenantType.RESELLER,
        contact_email="billing@apexreseller.com",
    )


@pytest.fixture
def customer_tenant_a(db, reseller_tenant):
    return Tenant.objects.create(
        name="Alpha E-Commerce",
        slug="alpha-ecommerce",
        tenant_type=TenantType.CUSTOMER,
        parent_reseller=reseller_tenant,
        contact_email="dev@alpha.com",
    )


@pytest.fixture
def customer_tenant_b(db):
    return Tenant.objects.create(
        name="Beta Fintech",
        slug="beta-fintech",
        tenant_type=TenantType.CUSTOMER,
        contact_email="dev@beta.com",
    )


@pytest.fixture
def customer_user_a(db, customer_tenant_a):
    return User.objects.create_user(
        email="admin@alpha.com",
        password="CustomerPasswordA123!",
        role=UserRole.CUSTOMER,
        tenant=customer_tenant_a,
    )


@pytest.fixture
def customer_user_b(db, customer_tenant_b):
    return User.objects.create_user(
        email="admin@beta.com",
        password="CustomerPasswordB123!",
        role=UserRole.CUSTOMER,
        tenant=customer_tenant_b,
    )


@pytest.mark.django_db
class TestTenancyInvariants:
    def test_nested_reseller_is_strictly_prohibited(self, reseller_tenant):
        """Rule: Nested resellers are forbidden. A Reseller cannot have a parent reseller."""
        nested_reseller = Tenant(
            name="Sub-Reseller Attempt",
            slug="sub-reseller",
            tenant_type=TenantType.RESELLER,
            parent_reseller=reseller_tenant,
        )
        with pytest.raises(ValidationError) as exc:
            nested_reseller.clean()
        assert "parent_reseller" in exc.value.message_dict

    def test_single_application_per_customer_in_mvp(self, customer_tenant_a):
        """Rule (Section 3 of Implementation Plan): Exactly one application per customer in MVP."""
        app1 = Application.objects.create(
            tenant=customer_tenant_a,
            name="App One",
            app_id="app_alpha_01",
        )
        assert app1.pk is not None

        # Attempting to create a second application for the same tenant must raise ValidationError
        app2 = Application(
            tenant=customer_tenant_a,
            name="App Two",
            app_id="app_alpha_02",
        )
        with pytest.raises(ValidationError) as exc:
            app2.clean()
        assert "tenant" in exc.value.message_dict


@pytest.mark.django_db
class TestApiKeySecurityAndHashing:
    def test_api_key_generation_and_digest_storage(self, customer_tenant_a):
        """Verifies only the SHA-256 hash and non-secret prefix are stored."""
        app = Application.objects.create(tenant=customer_tenant_a, name="App Alpha", app_id="app_alpha_001")
        api_key, raw_key = ApiKey.generate(
            tenant=customer_tenant_a,
            application=app,
            name="Test Key",
            environment=ApiKeyEnvironment.LIVE,
            scopes=[ApiKeyScope.OTP_SEND, ApiKeyScope.OTP_VERIFY],
        )

        assert raw_key.startswith("val_live_")
        assert api_key.prefix in raw_key
        # Verify the database DOES NOT store the raw secret key
        assert raw_key != api_key.hashed_key
        assert len(api_key.hashed_key) == 64  # SHA-256 hex digest length

        # Verify cryptographic constant-time match
        assert api_key.verify_secret(raw_key) is True
        assert api_key.verify_secret(raw_key + "invalid") is False


@pytest.mark.django_db
class TestCrossTenantIdorProtection:
    def test_customer_cannot_view_or_revoke_other_tenant_keys(
        self, customer_user_a, customer_user_b, customer_tenant_a, customer_tenant_b
    ):
        """
        Cross-Tenant IDOR Test:
        Tenant B must not be able to list or revoke Tenant A's API keys.
        """
        client_a = APIClient()
        client_a.force_authenticate(user=customer_user_a)

        # Tenant A creates an API key
        create_resp = client_a.post(
            reverse("api-key-list-create"),
            {
                "name": "Alpha Production Key",
                "environment": "LIVE",
                "scopes": ["otp:send", "otp:verify"],
            },
            format="json",
        )
        assert create_resp.status_code == 201
        alpha_key_id = create_resp.json()["data"]["id"]
        alpha_raw_key = create_resp.json()["data"]["secret_key"]
        assert alpha_raw_key is not None

        # Tenant B logs in
        client_b = APIClient()
        client_b.force_authenticate(user=customer_user_b)

        # 1. Tenant B lists keys -> sees 0 keys
        list_resp_b = client_b.get(reverse("api-key-list-create"))
        assert list_resp_b.status_code == 200
        assert len(list_resp_b.json()["data"]) == 0

        # 2. Tenant B attempts IDOR attack to revoke Tenant A's key -> must return 404 Not Found
        revoke_url = reverse("api-key-revoke", kwargs={"key_id": alpha_key_id})
        attack_resp = client_b.post(revoke_url)
        assert attack_resp.status_code == 404

        # Verify Tenant A's key is STILL active
        key_record = ApiKey.objects.get(id=alpha_key_id)
        assert key_record.is_active is True

        # 3. Tenant A revokes their own key -> succeeds
        valid_revoke_resp = client_a.post(revoke_url)
        assert valid_revoke_resp.status_code == 200
        key_record.refresh_from_db()
        assert key_record.is_active is False


@pytest.mark.django_db
class TestApiKeyAuthenticationAndLifecycle:
    def test_authentication_with_valid_key(self, customer_tenant_a):
        app = Application.objects.create(tenant=customer_tenant_a, name="App Alpha", app_id="app_alpha_test")
        api_key, raw_key = ApiKey.generate(
            tenant=customer_tenant_a,
            application=app,
            name="Valid Key",
        )

        client = APIClient()
        # Make a request using the valid API key in header
        client.credentials(HTTP_X_API_KEY=raw_key)
        resp = client.get(reverse("api-key-list-create"))
        assert resp.status_code == 200
        assert len(resp.json()["data"]) == 1

    def test_revoked_key_fails_authentication(self, customer_tenant_a):
        app = Application.objects.create(tenant=customer_tenant_a, name="App Alpha", app_id="app_alpha_test_rev")
        api_key, raw_key = ApiKey.generate(
            tenant=customer_tenant_a,
            application=app,
            name="Revoked Key",
        )
        api_key.revoke()

        client = APIClient()
        client.credentials(HTTP_X_API_KEY=raw_key)
        resp = client.get(reverse("api-key-list-create"))
        assert resp.status_code == 401
        assert resp.json()["error"]["code"] == "API_KEY_REVOKED"

    def test_inactive_and_suspended_tenant_rejected(self, customer_tenant_a):
        app = Application.objects.create(tenant=customer_tenant_a, name="App Alpha", app_id="app_alpha_test_susp")
        api_key, raw_key = ApiKey.generate(
            tenant=customer_tenant_a,
            application=app,
        )

        client = APIClient()
        client.credentials(HTTP_X_API_KEY=raw_key)

        # Case 1: Suspended tenant
        customer_tenant_a.is_suspended = True
        customer_tenant_a.save()
        resp = client.get(reverse("api-key-list-create"))
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "ACCOUNT_SUSPENDED"

        # Case 2: Inactive tenant
        customer_tenant_a.is_suspended = False
        customer_tenant_a.is_active = False
        customer_tenant_a.save()
        resp = client.get(reverse("api-key-list-create"))
        assert resp.status_code == 403
        assert resp.json()["error"]["code"] == "ACCOUNT_INACTIVE"

    def test_ip_allowlist_enforcement(self, customer_tenant_a):
        app = Application.objects.create(tenant=customer_tenant_a, name="App Alpha", app_id="app_alpha_ip_test")
        api_key, raw_key = ApiKey.generate(tenant=customer_tenant_a, application=app)

        # Configure allowlist: only 198.51.100.25 allowed
        TenantIpRule.objects.create(tenant=customer_tenant_a, ip_address="198.51.100.25", is_active=True)

        client = APIClient()
        client.credentials(HTTP_X_API_KEY=raw_key)

        # Request from unauthorized IP -> 403 IP_NOT_ALLOWLISTED
        resp_unauth = client.get(reverse("api-key-list-create"), REMOTE_ADDR="203.0.113.50")
        assert resp_unauth.status_code == 403
        assert resp_unauth.json()["error"]["code"] == "IP_NOT_ALLOWLISTED"

        # Request from allowlisted IP -> 200 OK
        resp_auth = client.get(reverse("api-key-list-create"), REMOTE_ADDR="198.51.100.25")
        assert resp_auth.status_code == 200
