from django.urls import path

from apps.wallet.views import (
    RechargeRequestView,
    WalletAlertSettingsView,
    WalletBalanceView,
    WalletTransactionsView,
)

app_name = "wallet"

urlpatterns = [
    path("balance/", WalletBalanceView.as_view(), name="wallet-balance"),
    path("transactions/", WalletTransactionsView.as_view(), name="wallet-transactions"),
    path("recharge-requests/", RechargeRequestView.as_view(), name="wallet-recharge-requests"),
    path("alert-settings/", WalletAlertSettingsView.as_view(), name="wallet-alert-settings"),
]
