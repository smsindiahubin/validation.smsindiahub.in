from django.urls import path
from apps.accounts.auth_views import (
    ForgotPasswordResetView,
    ForgotPasswordSendOtpView,
    ForgotPasswordVerifyOtpView,
    ImpersonateConsumeView,
    LoginView,
    LogoutView,
    MeView,
)
from apps.accounts.views import AdminManagementView

urlpatterns = [
    path("login/", LoginView.as_view(), name="account-login"),
    path("login", LoginView.as_view(), name="account-login-noslash"),
    path("forgot-password/send-otp/", ForgotPasswordSendOtpView.as_view(), name="forgot-password-send-otp"),
    path("forgot-password/send-otp", ForgotPasswordSendOtpView.as_view(), name="forgot-password-send-otp-noslash"),
    path("forgot-password/verify-otp/", ForgotPasswordVerifyOtpView.as_view(), name="forgot-password-verify-otp"),
    path("forgot-password/verify-otp", ForgotPasswordVerifyOtpView.as_view(), name="forgot-password-verify-otp-noslash"),
    path("forgot-password/reset/", ForgotPasswordResetView.as_view(), name="forgot-password-reset"),
    path("forgot-password/reset", ForgotPasswordResetView.as_view(), name="forgot-password-reset-noslash"),
    path("impersonate-consume/", ImpersonateConsumeView.as_view(), name="account-impersonate-consume"),
    path("impersonate-consume", ImpersonateConsumeView.as_view(), name="account-impersonate-consume-noslash"),
    path("logout/", LogoutView.as_view(), name="account-logout"),
    path("logout", LogoutView.as_view(), name="account-logout-noslash"),
    path("me/", MeView.as_view(), name="account-me"),
    path("me", MeView.as_view(), name="account-me-noslash"),
    path("admins/", AdminManagementView.as_view(), name="admin-management"),
    path("admins", AdminManagementView.as_view(), name="admin-management-noslash"),
]
