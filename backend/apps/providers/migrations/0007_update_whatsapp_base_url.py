from django.db import migrations


def update_legacy_whatsapp_url(apps, schema_editor):
    TenantWhatsAppConfig = apps.get_model("providers", "TenantWhatsAppConfig")
    TenantWhatsAppConfig.objects.filter(api_base_url="https://rcspro.in/v23.0").update(
        api_base_url="https://omni.smsindiahub.in/v23.0"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("providers", "0006_tenantvoiceconfig_api_base_url_and_more"),
    ]

    operations = [
        migrations.RunPython(update_legacy_whatsapp_url, migrations.RunPython.noop),
    ]
