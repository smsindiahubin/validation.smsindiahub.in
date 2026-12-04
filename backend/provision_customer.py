import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
django.setup()

from decimal import Decimal
from django.utils import timezone
from apps.accounts.models import User, UserRole
from apps.tenants.models import Tenant, TenantType
from apps.wallet.services import WalletService
from apps.pricing.models import ServicePrice, ChannelType, BillingUnit
from apps.templates.models import DltTemplate, TemplateStatus
from apps.providers.models import TenantEmailConfig
from apps.api_keys.models import ApiKey
from apps.applications.models import Application

# 1. Super Admin Verification
admin_email = "info@smsindiahub.in"
admin_user = User.objects.filter(email=admin_email).first()
if not admin_user:
    admin_tenant, _ = Tenant.objects.get_or_create(
        name="SMSIndiaHub Operations",
        tenant_type=TenantType.SUPER_ADMIN,
        defaults={"is_active": True}
    )
    admin_user = User.objects.create_superuser(
        email=admin_email,
        password="Admin@123456",
        first_name="Super",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        tenant=admin_tenant,
        is_active=True
    )
    print("Created Super Admin:", admin_email)
else:
    admin_user.set_password("Admin@123456")
    admin_user.role = UserRole.SUPER_ADMIN
    admin_user.is_active = True
    admin_user.save()
    print("Updated Super Admin:", admin_email)

# 2. Customer User Provisioning
customer_email = "client.enterprise@smsindiahub.in"
company_name = "Apex Retail Solutions Pvt Ltd"
customer_tenant = Tenant.objects.filter(contact_email=customer_email).first()
if not customer_tenant:
    customer_tenant = Tenant.objects.create(
        name=company_name,
        company_name=company_name,
        contact_email=customer_email,
        contact_phone="+919876543210",
        gst_number="23AAACA1234A1Z5",
        billing_address="Plot 42, Electronic Complex, Indore, MP - 452010",
        tenant_type=TenantType.CUSTOMER,
        is_active=True,
        is_suspended=False,
    )
    print("Created Customer Tenant:", customer_tenant.name)
else:
    customer_tenant.company_name = company_name
    customer_tenant.is_active = True
    customer_tenant.is_suspended = False
    customer_tenant.save()
    print("Existing Customer Tenant:", customer_tenant.name)

customer_user = User.objects.filter(email=customer_email).first()
if not customer_user:
    customer_user = User.objects.create_user(
        email=customer_email,
        password="Customer@123456",
        first_name="Vikram",
        last_name="Malhotra",
        phone="+919876543210",
        role=UserRole.CUSTOMER,
        tenant=customer_tenant,
        is_active=True,
    )
    print("Created Customer User:", customer_email)
else:
    customer_user.set_password("Customer@123456")
    customer_user.role = UserRole.CUSTOMER
    customer_user.tenant = customer_tenant
    customer_user.is_active = True
    customer_user.save()
    print("Updated Customer User:", customer_email)

# 3. Customer Wallet Provisioning
wallet = WalletService.get_or_create_wallet(customer_tenant)
if wallet.balance_paise < 500000:
    credit_amount = 500000 - wallet.balance_paise
    WalletService.credit_wallet(
        tenant=customer_tenant,
        amount_paise=credit_amount,
        reference_id=f"ONBOARD_{customer_tenant.id.hex[:8]}",
        reference_type="CREDIT",
        description="Initial onboarding balance of Rs 5,000.00",
    )
    wallet.refresh_from_db()
print(f"Customer Wallet Balance: Rs {wallet.balance_paise / 100:.2f}")

# 4. Custom Service Pricing (All 5 Services)
rates = [
    (ChannelType.SMS, 20),         # Rs 0.20
    (ChannelType.WHATSAPP, 25),    # Rs 0.25
    (ChannelType.VOICE, 35),       # Rs 0.35
    (ChannelType.EMAIL, 5),        # Rs 0.05
    (ChannelType.MISSED_CALL, 15), # Rs 0.15
]
for ch, paise in rates:
    sp, _ = ServicePrice.objects.update_or_create(
        tenant=customer_tenant,
        channel=ch,
        route="DEFAULT",
        defaults={
            "purchase_price_paise": max(1, int(paise * 0.7)),
            "selling_price_paise": paise,
            "currency": "INR",
            "unit": BillingUnit.PER_SUBMISSION,
            "is_active": True,
            "effective_from": timezone.now(),
        }
    )
    print(f"Service Price [{ch}]: Rs {sp.selling_price_paise / 100:.2f} (Custom={sp.tenant_id == customer_tenant.id})")

# 5. DLT Templates with ##var##
# SMS OTP template as requested by user
DltTemplate.objects.update_or_create(
    tenant=customer_tenant,
    dlt_template_id="1007259412996365221",
    defaults={
        "template_name": "Login OTP Verification",
        "pe_id": "1001376214913784124",
        "category": "OTP",
        "sender_header": "IIDMTB",
        "channel": ChannelType.SMS,
        "template_body": "The OTP for login is ##var##.IIDMT",
        "status": TemplateStatus.APPROVED,
        "is_active": True,
    }
)
# WhatsApp OTP template
DltTemplate.objects.update_or_create(
    tenant=customer_tenant,
    channel=ChannelType.WHATSAPP,
    category="OTP",
    defaults={
        "template_name": "WhatsApp Secure Login",
        "pe_id": "1001376214913784124",
        "dlt_template_id": "WHA100192837482910",
        "sender_header": "SMSHUB",
        "template_body": "Your WhatsApp verification code for SMSIndiaHub is ##var##. Valid for 5 minutes.",
        "status": TemplateStatus.APPROVED,
        "is_active": True,
    }
)
# Voice OTP template
DltTemplate.objects.update_or_create(
    tenant=customer_tenant,
    channel=ChannelType.VOICE,
    category="OTP",
    defaults={
        "template_name": "Voice Call Verification",
        "pe_id": "1001376214913784124",
        "dlt_template_id": "VOC100192837482911",
        "sender_header": "SMSHUB",
        "template_body": "Hello, your authentication code is ##var##. Repeat, your code is ##var##.",
        "status": TemplateStatus.APPROVED,
        "is_active": True,
    }
)
# Email OTP template
DltTemplate.objects.update_or_create(
    tenant=customer_tenant,
    channel=ChannelType.EMAIL,
    category="OTP",
    defaults={
        "template_name": "SMSINDIAHUB emails",
        "pe_id": "1001376214913784124",
        "dlt_template_id": "d-231f609c79ea48669aff7d4f278d301c",
        "sender_header": "SMSHUB",
        "template_body": "Your verification code for SMSIndiaHub is ##var##. Valid for 5 minutes. Do not share this OTP with anyone.",
        "status": TemplateStatus.APPROVED,
        "is_active": True,
    }
)
# Missed Call template
DltTemplate.objects.update_or_create(
    tenant=customer_tenant,
    channel=ChannelType.MISSED_CALL,
    category="OTP",
    defaults={
        "template_name": "Missed Call Authentication",
        "pe_id": "1001376214913784124",
        "dlt_template_id": "MSC100192837482913",
        "sender_header": "SMSHUB",
        "template_body": "Give a missed call to verify your number.",
        "status": TemplateStatus.APPROVED,
        "is_active": True,
    }
)
print("Saved 5 Multi-Channel Templates with ##var##.")

# 6. SendGrid Email Configuration
email_cfg, _ = TenantEmailConfig.objects.update_or_create(
    tenant=customer_tenant,
    defaults={
        "provider_name": "SENDGRID",
        "api_key": "SG.mock_initial_key_configure_in_dashboard",
        "from_email": "abhishek71smsindiahub@gmail.com",
        "from_name": "SMSIndiaHub Auth",
        "template_name": "SMSINDIAHUB emails",
        "template_id": "d-231f609c79ea48669aff7d4f278d301c",
        "contact_number": "+918305781001",
        "is_active": True,
    }
)
print(f"Configured SendGrid Email: from={email_cfg.from_email}, template={email_cfg.template_id}")

# 7. Production API Key
app, _ = Application.objects.get_or_create(
    tenant=customer_tenant,
    name="Apex Retail Production App",
    defaults={"is_active": True}
)
api_key = ApiKey.objects.filter(tenant=customer_tenant, application=app).first()
if not api_key:
    raw_key = ApiKey.generate(
        tenant=customer_tenant,
        application=app,
        name="Production Live API Key"
    )
    print(f"Generated Live API Key: {raw_key}")
else:
    print(f"Existing API Key Prefix: {api_key.prefix}")

print("PROVISIONING COMPLETED SUCCESSFULLY!")
