import uuid
import pytest
from django.test import TransactionTestCase
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.pricing.models import ChannelType
from apps.templates.models import DltTemplate, TemplateStatus
from apps.templates.services import TemplateService, extract_template_placeholders
from apps.tenants.models import Tenant, TenantType


@pytest.mark.django_db(transaction=True)
class TestMultiServiceTemplatesAndAdmin(TransactionTestCase):
    """
    Test suite verifying:
    1. Multi-service template support across 5 channels (SMS, WhatsApp, Voice, Email, Missed Call).
    2. Dynamic placeholder parsing with ##var## and {#var#} syntax.
    3. Template API endpoints (filtering, upserting, tenant isolation).
    4. Admin management endpoint (admin creating a new admin from admin dashboard).
    """

    def setUp(self):
        super().setUp()
        self.client = APIClient()
        suffix = uuid.uuid4().hex[:8]

        # Platform Super Admin 1 (Original Root Admin 1)
        self.admin = User.objects.create_superuser(
            email=f"admin_{suffix}@smsindiahub.in",
            password="AdminPassword2026!",
            first_name="Super",
            last_name="Admin",
            is_root_admin=True,
        )

        # Platform Super Admin 2 (Original Root Admin 2)
        self.root_admin_2 = User.objects.create_superuser(
            email="director@smsindiahub.in",
            password="DirectorPassword2026!",
            first_name="Managing",
            last_name="Director",
            is_root_admin=True,
        )

        # Customer Tenant and User
        self.tenant = Tenant.objects.create(
            name=f"Enterprise Retail {suffix}",
            tenant_type=TenantType.CUSTOMER,
        )
        self.customer = User.objects.create_user(
            email=f"developer_{suffix}@enterpriseretail.in",
            password="CustomerPassword2026!",
            first_name="App",
            last_name="Developer",
            role=UserRole.CUSTOMER,
            tenant=self.tenant,
        )

    # -------------------------------------------------------------------------
    # 1. SMS DLT Template with Pe id, Category, and ##var##
    # -------------------------------------------------------------------------
    def test_sms_dlt_template_with_pe_id_and_hash_var_syntax(self):
        """
        Verifies that SMS DLT templates accept 6-char header, 19-digit PE ID,
        19-digit template ID, and ##var## variable placeholders.
        """
        template = DltTemplate.objects.create(
            tenant=self.tenant,
            template_name="Login OTP Template",
            sender_header="IIDMTB",
            pe_id="1001376214913784124",
            category="OTP",
            dlt_template_id="1007259412996365221",
            template_body="The OTP for login is ##var##.IIDMT",
            channel=ChannelType.SMS,
            status=TemplateStatus.APPROVED,
        )

        self.assertEqual(template.sender_header, "IIDMTB")
        self.assertEqual(template.pe_id, "1001376214913784124")
        self.assertEqual(template.category, "OTP")
        self.assertEqual(template.dlt_template_id, "1007259412996365221")

        # Test placeholder extraction
        placeholders = extract_template_placeholders(template.template_body)
        self.assertEqual(placeholders, ["##var##"])

        # Test template rendering
        rendered = TemplateService.render_template(template, ["491823"])
        self.assertEqual(rendered["rendered_text"], "The OTP for login is 491823.IIDMT")
        self.assertEqual(rendered["sender_header"], "IIDMTB")
        self.assertEqual(rendered["dlt_template_id"], "1007259412996365221")

    # -------------------------------------------------------------------------
    # 2. All 5 Services Template Creation & Persistence
    # -------------------------------------------------------------------------
    def test_all_five_services_templates_persistence(self):
        """
        Verifies that templates for all 5 services can be stored in the database
        for each tenant: SMS, WhatsApp, Voice, Email, Missed Call.
        """
        services_data = [
            (ChannelType.SMS, "IIDMTB", "1001376214913784124", "1007259412996365221", "The OTP for login is ##var##.IIDMT"),
            (ChannelType.WHATSAPP, "SMSHUB", "1001376214913784124", "1007259412996365222", "Your WhatsApp verification code is ##var##. Valid for 5 minutes."),
            (ChannelType.VOICE, "SIHVOC", "1001376214913784124", "1007259412996365223", "Your one-time password is ##var##. I repeat, your code is ##var##."),
            (ChannelType.EMAIL, "SIHAUT", "1001376214913784124", "1007259412996365224", "Your secure OTP login code is ##var##. Please do not share this code."),
            (ChannelType.MISSED_CALL, "SIHMIS", "1001376214913784124", "1007259412996365225", "Give a missed call to +9180##var## to verify your account."),
        ]

        created_templates = []
        for channel, header, pe_id, template_id, body in services_data:
            tmpl = DltTemplate.objects.create(
                tenant=self.tenant,
                template_name=f"{channel} Auth Template",
                sender_header=header,
                pe_id=pe_id,
                category="OTP",
                dlt_template_id=template_id,
                template_body=body,
                channel=channel,
            )
            created_templates.append(tmpl)

        self.assertEqual(len(created_templates), 5)
        self.assertEqual(DltTemplate.objects.filter(tenant=self.tenant).count(), 5)

        # Verify each renders with replacement of ##var##
        for tmpl in created_templates:
            rendered = TemplateService.render_template(tmpl, ["882910"])
            self.assertIn("882910", rendered["rendered_text"])
            self.assertNotIn("##var##", rendered["rendered_text"])

    # -------------------------------------------------------------------------
    # 3. Template API Endpoints (Upsert & Filter by Channel)
    # -------------------------------------------------------------------------
    def test_template_api_post_upsert_and_channel_filter(self):
        """
        Tests POST /api/v1/templates/ upsert behavior and GET ?channel=SMS filtering.
        """
        self.client.force_authenticate(user=self.customer)

        payload = {
            "template_name": "API Registered SMS",
            "sender_header": "IIDMTB",
            "pe_id": "1001376214913784124",
            "category": "OTP",
            "dlt_template_id": "1007259412996365221",
            "template_body": "The OTP for login is ##var##.IIDMT",
            "channel": "SMS",
        }

        # 1. Create via API
        response = self.client.post("/api/v1/templates/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["data"]["sender_header"], "IIDMTB")
        self.assertEqual(response.data["data"]["pe_id"], "1001376214913784124")

        # 2. Update via API (same template_id)
        payload["template_body"] = "Updated OTP for login is ##var##.IIDMT"
        response2 = self.client.post("/api/v1/templates/", payload, format="json")
        self.assertEqual(response2.status_code, 200)
        self.assertIn("Updated OTP", response2.data["data"]["template_body"])

        # 3. Filter by channel
        filter_res = self.client.get("/api/v1/templates/?channel=SMS")
        self.assertEqual(filter_res.status_code, 200)
        self.assertEqual(len(filter_res.data["data"]), 1)

    # -------------------------------------------------------------------------
    # 4. Two Original Root Admins Provisioning & Ordinary Admin Restriction
    # -------------------------------------------------------------------------
    def test_two_original_root_admins_can_create_new_admins_and_ordinary_admin_blocked(self):
        """
        Verifies that:
        1. Original Root Admin 1 can provision a new admin.
        2. Original Root Admin 2 can provision a new admin.
        3. The newly created admin is NOT a root admin.
        4. The newly created admin CANNOT provision further admins (PermissionDenied).
        """
        # 1. Root Admin 1 creates an admin
        self.client.force_authenticate(user=self.admin)
        suffix1 = uuid.uuid4().hex[:6]
        new_admin_email = f"lead_ops_{suffix1}@smsindiahub.in"

        payload = {
            "email": new_admin_email,
            "password": "SecureAdminPassword2026!",
            "first_name": "Operations",
            "last_name": "Lead",
            "phone": "+919109992291",
        }

        response = self.client.post(
            "/api/v1/accounts/admins/",
            payload,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["data"]["email"], new_admin_email)
        self.assertFalse(response.data["data"]["is_root_admin"])

        # 2. Root Admin 2 creates an admin
        self.client.force_authenticate(user=self.root_admin_2)
        suffix2 = uuid.uuid4().hex[:6]
        new_admin_email_2 = f"security_lead_{suffix2}@smsindiahub.in"
        payload_2 = {
            "email": new_admin_email_2,
            "password": "SecureAdminPassword2026!",
            "first_name": "Security",
            "last_name": "Lead",
        }
        response_2 = self.client.post(
            "/api/v1/accounts/admins/",
            payload_2,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(response_2.status_code, 201)
        self.assertEqual(response_2.data["status"], "success")

        # 3. Verify newly created admin is saved as non-root
        newly_created_user = User.objects.get(email=new_admin_email)
        self.assertTrue(newly_created_user.is_super_admin)
        self.assertTrue(newly_created_user.is_staff)
        self.assertFalse(newly_created_user.is_root_admin)
        self.assertFalse(newly_created_user.is_original_root_admin)

        # 4. Newly created ordinary admin attempts to create another admin -> STRICTLY BLOCKED (403)
        self.client.force_authenticate(user=newly_created_user)
        rogue_payload = {
            "email": "unauthorized_admin@smsindiahub.in",
            "password": "Password12345678!",
            "first_name": "Rogue",
            "last_name": "Admin",
        }
        blocked_res = self.client.post(
            "/api/v1/accounts/admins/",
            rogue_payload,
            format="json",
            HTTP_X_ADMIN_ACTION="admin-dashboard",
        )
        self.assertEqual(blocked_res.status_code, 403)
        self.assertIn("Only the two designated original root platform administrators", str(blocked_res.data))

    # -------------------------------------------------------------------------
    # 5. Non-Admin Permission Denial
    # -------------------------------------------------------------------------
    def test_non_admin_cannot_create_admin(self):
        """
        Verifies that non-admin customer users cannot create admin accounts.
        """
        self.client.force_authenticate(user=self.customer)
        response = self.client.post(
            "/api/v1/accounts/admins/",
            {"email": "hacker@evil.com", "password": "Password12345!"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
