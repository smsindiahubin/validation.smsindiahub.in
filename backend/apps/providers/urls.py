from django.urls import path
from apps.providers.views import (
    SendGridEmailDispatchView,
    TenantEmailConfigView,
    TenantVoiceConfigView,
    TenantWhatsAppConfigView,
)

urlpatterns = [
    path("email-config/", TenantEmailConfigView.as_view(), name="tenant-email-config"),
    path("email-dispatch/", SendGridEmailDispatchView.as_view(), name="sendgrid-email-dispatch"),
    path("whatsapp-config/", TenantWhatsAppConfigView.as_view(), name="tenant-whatsapp-config"),
    path("voice-config/", TenantVoiceConfigView.as_view(), name="tenant-voice-config"),
]
