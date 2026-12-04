from django.urls import path
from apps.telephony.views import (
    InboundCallWebhookView,
    MissedCallAssignedNumberView,
    MissedCallRecordsListView,
    MissedCallRequestCreateView,
    MissedCallRequestDetailView,
    MissedCallSimulateView,
)

urlpatterns = [
    # Customer APIs
    path("missed-call/assigned-number/", MissedCallAssignedNumberView.as_view(), name="missed-call-assigned-number"),
    path("missed-call/requests/", MissedCallRequestCreateView.as_view(), name="missed-call-request-create"),
    path("missed-call/requests/<uuid:request_id>/", MissedCallRequestDetailView.as_view(), name="missed-call-request-detail"),
    path("missed-call/records/", MissedCallRecordsListView.as_view(), name="missed-call-records-list"),
    path("missed-call/simulate/", MissedCallSimulateView.as_view(), name="missed-call-simulate"),
    # Telephony Provider Webhook
    path("missed-call/webhook/", InboundCallWebhookView.as_view(), name="missed-call-webhook"),
]
