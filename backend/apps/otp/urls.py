from django.urls import path

from apps.otp.views import (
    OtpFallbackView,
    OtpPolicyView,
    OtpRequestDetailView,
    OtpRequestListView,
    OtpSendView,
    OtpVerifyView,
)

app_name = "otp"

urlpatterns = [
    path("send/", OtpSendView.as_view(), name="otp-send"),
    path("verify/", OtpVerifyView.as_view(), name="otp-verify"),
    path("fallback/", OtpFallbackView.as_view(), name="otp-fallback"),
    path("policy/", OtpPolicyView.as_view(), name="otp-policy"),
    path("requests/", OtpRequestListView.as_view(), name="otp-request-list"),
    path("requests/<uuid:request_id>/", OtpRequestDetailView.as_view(), name="otp-request-detail"),
]
