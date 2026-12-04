from datetime import timedelta
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User, UserRole
from apps.applications.models import Application
from apps.audit.models import AuditAction, AuditLog
from apps.audit.services import AuditService, RetentionPolicyService, SupportTraceabilityService
from apps.delivery.models import DeliveryAttempt, DeliveryStatus, OutboxEvent, OutboxStatus
from apps.otp.models import OtpPolicy, OtpRequest, OtpStatus
from apps.pricing.models import ChannelType
from apps.reporting.services import ReportingService
from apps.templates.models import DltTemplate, TemplateStatus
from apps.templates.services import TemplateService, calculate_sms_segments
from apps.tenants.models import Tenant, TenantType
from apps.wallet.models import TransactionType, Wallet, WalletTransaction


class CommercialSprint5Tests(TestCase):
    def setUp(self):
        self.client = APIClient()

        # Create Tenant A (Customer)
        self.tenant_a = Tenant.objects.create(
            name="Alpha Corp",
            slug="alpha-corp",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user_a = User.objects.create_user(
            email="admin@alpha.com",
            password="SecurePass2026!",
            tenant=self.tenant_a,
            role=UserRole.CUSTOMER,
        )
        self.app_a = Application.objects.create(
            tenant=self.tenant_a,
            name="Alpha Primary App",
        )
        self.wallet_a = Wallet.objects.create(
            tenant=self.tenant_a,
            balance_paise=50000,  # ₹500
            reserved_paise=0,
        )

        # Create Tenant B (Competitor Customer)
        self.tenant_b = Tenant.objects.create(
            name="Beta Ltd",
            slug="beta-ltd",
            tenant_type=TenantType.CUSTOMER,
        )
        self.user_b = User.objects.create_user(
            email="admin@beta.com",
            password="SecurePass2026!",
            tenant=self.tenant_b,
            role=UserRole.CUSTOMER,
        )

    # =========================================================================
    # 1. DLT TEMPLATE TESTS
    # =========================================================================

    def test_dlt_template_creation_and_header_validation(self):
        """DLT template requires 6-letter uppercase alphabetic header and numeric template ID."""
        template = DltTemplate.objects.create(
            tenant=self.tenant_a,
            template_name="Login OTP",
            dlt_template_id="1107161234567890123",
            sender_header="smshub",  # lowercase will be converted to uppercase
            channel=ChannelType.SMS,
            template_body="Your verification code for Alpha is {#var#}. Valid for 5 minutes.",
        )
        self.assertEqual(template.sender_header, "SMSHUB")
        self.assertEqual(template.status, TemplateStatus.APPROVED)

        # Invalid header: numbers or wrong length
        with self.assertRaises(ValidationError):
            DltTemplate.objects.create(
                tenant=self.tenant_a,
                template_name="Invalid Header",
                dlt_template_id="1107161234567890124",
                sender_header="SMS123",  # alphanumeric not allowed for TRAI SMS header
                template_body="Test {#var#}",
            )

    def test_sms_segment_calculation_gsm7_vs_unicode(self):
        """Verify accurate segment calculations for GSM-7 (160/153) and Unicode (70/67)."""
        # Short GSM-7
        gsm_short = "Your OTP is 123456. Valid for 5 mins."
        res_short = calculate_sms_segments(gsm_short)
        self.assertFalse(res_short["is_unicode"])
        self.assertEqual(res_short["segments"], 1)

        # Long GSM-7 (> 160 chars)
        gsm_long = "A" * 165
        res_long = calculate_sms_segments(gsm_long)
        self.assertFalse(res_long["is_unicode"])
        self.assertEqual(res_long["segments"], 2)  # ceil(165 / 153) = 2

        # Unicode (Hindi text)
        unicode_text = "आपका सत्यापन कोड 123456 है।"
        res_uni = calculate_sms_segments(unicode_text)
        self.assertTrue(res_uni["is_unicode"])
        self.assertEqual(res_uni["encoding"], "Unicode (UCS-2)")
        self.assertEqual(res_uni["segments"], 1)

        # Long Unicode (> 70 chars)
        unicode_long = "आपका सत्यापन कोड 123456 है। यह 5 मिनट के लिए मान्य है। कृपया इसे किसी के साथ साझा न करें।"
        res_uni_long = calculate_sms_segments(unicode_long)
        self.assertTrue(res_uni_long["is_unicode"])
        self.assertGreater(res_uni_long["segments"], 1)

    def test_template_rendering_with_placeholders(self):
        """Render template with dynamic variable substitution."""
        template = DltTemplate.objects.create(
            tenant=self.tenant_a,
            template_name="OTP Alert",
            dlt_template_id="1107169999999999999",
            sender_header="ALPHAC",
            template_body="Your OTP for login is {#var#}. Do not share with anyone. Code expires in {#var#} mins.",
        )

        rendered = TemplateService.render_template(template, ["458921", "10"])
        self.assertIn("Your OTP for login is 458921.", rendered["rendered_text"])
        self.assertIn("Code expires in 10 mins.", rendered["rendered_text"])
        self.assertEqual(rendered["segment_info"]["segments"], 1)

    def test_template_tenant_isolation_via_api(self):
        """Tenant B cannot access or modify Tenant A's DLT templates."""
        template_a = DltTemplate.objects.create(
            tenant=self.tenant_a,
            template_name="Alpha Secret Template",
            dlt_template_id="1107161111111111111",
            sender_header="ALPHAC",
            template_body="Hello {#var#}",
        )

        # Authenticate as Tenant B
        self.client.force_authenticate(user=self.user_b)
        response = self.client.get(f"/api/v1/templates/{template_a.id}/")
        self.assertEqual(response.status_code, 404)

        # Deleting Tenant A's template by Tenant B must fail with 404
        del_resp = self.client.delete(f"/api/v1/templates/{template_a.id}/")
        self.assertEqual(del_resp.status_code, 404)

    # =========================================================================
    # 2. REPORTING & AGGREGATE TESTS
    # =========================================================================

    def test_usage_and_delivery_reports_with_tenant_scoping(self):
        """Reporting aggregates metrics accurately and enforces tenant boundaries."""
        now = timezone.now()

        # Seed OTP requests for Tenant A
        req1 = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543210",
            hashed_otp="hash1",
            status=OtpStatus.VERIFIED,
            activated_at=now - timedelta(minutes=10),
            expires_at=now + timedelta(minutes=5),
        )
        DeliveryAttempt.objects.create(
            otp_request=req1,
            attempt_number=1,
            status=DeliveryStatus.DELIVERED,
            submitted_at=now - timedelta(minutes=10),
            delivered_at=now - timedelta(minutes=9),
        )

        req2 = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919876543211",
            hashed_otp="hash2",
            status=OtpStatus.EXPIRED,
            activated_at=now - timedelta(hours=1),
            expires_at=now - timedelta(minutes=30),
        )

        # Seed spend in WalletTransaction
        WalletTransaction.objects.create(
            wallet=self.wallet_a,
            tenant=self.tenant_a,
            transaction_type=TransactionType.CAPTURE,
            amount_paise=25,  # ₹0.25
            balance_after_paise=49975,
            reserved_after_paise=0,
            reference_id="ref-test-01",
        )

        # Query usage summary via service
        usage = ReportingService.get_tenant_usage_summary(self.tenant_a)
        self.assertEqual(usage["total_requests"], 2)
        self.assertEqual(usage["verified_count"], 1)
        self.assertEqual(usage["expired_count"], 1)
        self.assertEqual(usage["verification_success_rate"], 50.0)
        self.assertEqual(usage["total_spent_paise"], 25)
        self.assertEqual(usage["total_spent_inr"], 0.25)

        # Tenant B must see ZERO requests for their tenant
        usage_b = ReportingService.get_tenant_usage_summary(self.tenant_b)
        self.assertEqual(usage_b["total_requests"], 0)
        self.assertEqual(usage_b["total_spent_paise"], 0)

        # CSV Activity Export for Tenant A
        csv_data = ReportingService.export_activity_csv(self.tenant_a)
        self.assertIn("Request ID", csv_data)
        self.assertIn("+9198****3210", csv_data)  # Masked recipient
        self.assertNotIn("hash1", csv_data)  # Redacted secret/hash

    # =========================================================================
    # 3. AUDIT & 90-DAY RETENTION TESTS
    # =========================================================================

    def test_audit_logging(self):
        """AuditService records immutable administrative action logs."""
        log = AuditService.log_action(
            actor_email=self.user_a.email,
            actor_role="CUSTOMER",
            action=AuditAction.API_KEY_CREATED,
            resource_type="ApiKey",
            resource_id="key-uuid-1234",
            tenant=self.tenant_a,
            ip_address="192.168.1.100",
            details={"key_name": "Production Server Key"},
        )
        self.assertIsNotNone(log.id)
        self.assertEqual(log.action, AuditAction.API_KEY_CREATED)
        self.assertEqual(log.actor_email, self.user_a.email)

    def test_90_day_retention_preserves_financial_and_audit_records(self):
        """
        CRITICAL INVARIANT:
        Operational logs (terminal OtpRequest, processed OutboxEvent) older than 90 days are purged.
        Financial ledgers (WalletTransaction) and Audit logs (AuditLog) are NEVER purged.
        """
        old_timestamp = timezone.now() - timedelta(days=100)
        recent_timestamp = timezone.now() - timedelta(days=10)

        # 1. Old terminal OtpRequest (should be purged)
        old_otp = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919000000001",
            hashed_otp="old_hash",
            status=OtpStatus.VERIFIED,
        )
        OtpRequest.objects.filter(id=old_otp.id).update(created_at=old_timestamp)

        # 2. Recent terminal OtpRequest (should NOT be purged)
        recent_otp = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919000000002",
            hashed_otp="recent_hash",
            status=OtpStatus.VERIFIED,
        )
        OtpRequest.objects.filter(id=recent_otp.id).update(created_at=recent_timestamp)

        # 3. Old OutboxEvent (should be purged)
        old_outbox = OutboxEvent.objects.create(
            event_type="DELIVERY_DISPATCH",
            aggregate_id=str(old_otp.id),
            payload={"test": "data"},
            status=OutboxStatus.COMPLETED,
        )
        OutboxEvent.objects.filter(id=old_outbox.id).update(created_at=old_timestamp)

        # 4. Old Financial Ledger Record (MUST BE PRESERVED PERMANENTLY!)
        old_tx = WalletTransaction.objects.create(
            wallet=self.wallet_a,
            tenant=self.tenant_a,
            transaction_type=TransactionType.CAPTURE,
            amount_paise=50,
            balance_after_paise=49950,
            reserved_after_paise=0,
            reference_id="old-fin-ref-999",
        )
        WalletTransaction.objects.filter(id=old_tx.id).update(created_at=old_timestamp)

        # 5. Old Audit Log Record (MUST BE PRESERVED PERMANENTLY!)
        old_audit = AuditLog.objects.create(
            tenant=self.tenant_a,
            actor_email="admin@alpha.com",
            actor_role="CUSTOMER",
            action=AuditAction.PRICE_UPDATED,
            resource_type="ServicePrice",
            resource_id="price-1",
        )
        AuditLog.objects.filter(id=old_audit.id).update(created_at=old_timestamp)

        # Execute 90-day retention purge
        purge_result = RetentionPolicyService.purge_expired_operational_logs(retention_days=90)

        # Assertions
        self.assertEqual(purge_result["otp_requests_purged"], 1)
        self.assertEqual(purge_result["outbox_events_purged"], 1)

        # Verify old OTP is deleted, but recent OTP remains
        self.assertFalse(OtpRequest.objects.filter(id=old_otp.id).exists())
        self.assertTrue(OtpRequest.objects.filter(id=recent_otp.id).exists())

        # CRITICAL VERIFICATION: Financial transaction and Audit log still exist!
        self.assertTrue(WalletTransaction.objects.filter(id=old_tx.id).exists())
        self.assertTrue(AuditLog.objects.filter(id=old_audit.id).exists())

    def test_support_traceability_redacts_secrets(self):
        """Support lookup returns diagnostics with masked recipient and no exposed plaintext secrets."""
        otp = OtpRequest.objects.create(
            tenant=self.tenant_a,
            application=self.app_a,
            recipient="+919988776655",
            hashed_otp="super_secret_digest_never_leak",
            status=OtpStatus.ACTIVE,
        )
        DeliveryAttempt.objects.create(
            otp_request=otp,
            attempt_number=1,
            status=DeliveryStatus.ACCEPTED,
            provider_reference_id="PRV-99912",
        )

        trace = SupportTraceabilityService.trace_request(str(otp.id), tenant=self.tenant_a)
        self.assertTrue(trace["found"])
        self.assertEqual(trace["recipient_masked"], "+919****6655")
        self.assertEqual(trace["status"], OtpStatus.ACTIVE)
        # Ensure digest is not present in trace payload
        self.assertNotIn("super_secret_digest_never_leak", str(trace))
