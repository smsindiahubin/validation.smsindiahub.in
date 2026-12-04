from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.wallet.models import RechargeRequest, TransactionType, WalletTransaction
from apps.wallet.serializers import (
    RechargeRequestCreateSerializer,
    RechargeRequestDetailSerializer,
    WalletBalanceSerializer,
    WalletTransactionSerializer,
)
from apps.wallet.services import WalletService
from common.exceptions import AuthenticationRequiredException


class BaseTenantView(APIView):
    """
    Base view resolving authenticated tenant strictly on server-side.
    Supports both API Key authentication and active logged-in customer browser sessions.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get_tenant(self, request):
        tenant = getattr(request.user, "tenant", None)
        if not tenant:
            raise AuthenticationRequiredException("Authenticated identity has no associated tenant account.")
        return tenant


class WalletBalanceView(BaseTenantView):
    """
    GET /api/v1/wallet/balance/
    Retrieve current balance, reserved amount, and available spendable funds for the authenticated tenant.
    """

    def get(self, request):
        tenant = self.get_tenant(request)
        wallet = WalletService.get_or_create_wallet(tenant)
        serializer = WalletBalanceSerializer(wallet)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )


class WalletTransactionsView(BaseTenantView):
    """
    GET /api/v1/wallet/transactions/
    Paginated, tenant-isolated immutable financial ledger history.
    """

    def get(self, request):
        tenant = self.get_tenant(request)
        tx_type = (request.query_params.get("type") or "").strip().upper()
        scope = (request.query_params.get("scope") or "").strip().lower()

        queryset = WalletTransaction.objects.filter(tenant=tenant).order_by("-created_at")
        if scope == "admin":
            queryset = queryset.filter(
                transaction_type__in=[TransactionType.CREDIT, TransactionType.DEBIT]
            )
        if tx_type:
            queryset = queryset.filter(transaction_type=tx_type)

        # Basic pagination: top 50 records by default
        try:
            limit = max(1, min(int(request.query_params.get("limit", 50)), 100))
        except (TypeError, ValueError):
            limit = 50
        transactions = queryset[:limit]

        serializer = WalletTransactionSerializer(transactions, many=True)
        return Response(
            {
                "status": "success",
                "data": {
                    "count": len(serializer.data),
                    "transactions": serializer.data,
                },
                "error": None,
            }
        )


class RechargeRequestView(BaseTenantView):
    """
    GET  /api/v1/wallet/recharge-requests/ - List recent manual recharge requests for authenticated tenant.
    POST /api/v1/wallet/recharge-requests/ - Submit a manual prepaid recharge request with bank UTR.
    """

    def get(self, request):
        tenant = self.get_tenant(request)
        requests_qs = RechargeRequest.objects.filter(tenant=tenant).order_by("-created_at")[:50]
        serializer = RechargeRequestDetailSerializer(requests_qs, many=True)
        return Response(
            {
                "status": "success",
                "data": serializer.data,
                "error": None,
            }
        )

    def post(self, request):
        tenant = self.get_tenant(request)
        serializer = RechargeRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = getattr(request.user, "user", None) or request.user
        # If user is ApiKeyPrincipal without underlying user record, fallback to first tenant admin
        if not hasattr(user, "is_authenticated") or not user.is_authenticated or not hasattr(user, "email"):
            admin_user = tenant.users.filter(is_active=True).first()
        else:
            admin_user = user

        recharge = serializer.save(tenant=tenant, requested_by=admin_user)
        detail_serializer = RechargeRequestDetailSerializer(recharge)
        return Response(
            {
                "status": "success",
                "data": detail_serializer.data,
                "error": None,
            },
            status=status.HTTP_201_CREATED,
        )


class WalletAlertSettingsView(BaseTenantView):
    """
    GET  /api/v1/wallet/alert-settings/
    POST /api/v1/wallet/alert-settings/
    Retrieves and updates low wallet balance email notification settings.
    """

    def get(self, request):
        tenant = self.get_tenant(request)
        wallet = WalletService.get_or_create_wallet(tenant)
        user_email = (
            tenant.contact_email
            or getattr(request.user, "email", "")
            or (tenant.users.filter(is_active=True).first().email if tenant.users.filter(is_active=True).exists() else "")
        )
        return Response(
            {
                "status": "success",
                "data": {
                    "threshold_inr": wallet.low_balance_alert_threshold_inr,
                    "enabled": wallet.low_balance_alert_enabled,
                    "registered_email": user_email,
                    "current_balance_inr": wallet.balance_inr,
                    "is_low_balance": wallet.is_low_balance,
                },
                "error": None,
            }
        )

    def post(self, request):
        tenant = self.get_tenant(request)
        wallet = WalletService.get_or_create_wallet(tenant)
        threshold_inr = request.data.get("threshold_inr")
        enabled = request.data.get("enabled")

        if threshold_inr is not None:
            try:
                threshold_val = int(threshold_inr)
                if threshold_val < 0:
                    raise ValueError
                wallet.low_balance_alert_threshold_paise = threshold_val * 100
            except (ValueError, TypeError):
                return Response(
                    {"status": "error", "message": "Invalid threshold amount. Must be a non-negative integer."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        if enabled is not None:
            wallet.low_balance_alert_enabled = bool(enabled)

        wallet.save(update_fields=["low_balance_alert_threshold_paise", "low_balance_alert_enabled", "updated_at"])

        if wallet.low_balance_alert_enabled and wallet.is_low_balance:
            from common.notifications import send_low_balance_alert_email

            send_low_balance_alert_email(wallet=wallet, force=True)

        user_email = (
            tenant.contact_email
            or getattr(request.user, "email", "")
            or (tenant.users.filter(is_active=True).first().email if tenant.users.filter(is_active=True).exists() else "")
        )
        return Response(
            {
                "status": "success",
                "message": "Low balance notification preferences updated successfully.",
                "data": {
                    "threshold_inr": wallet.low_balance_alert_threshold_inr,
                    "enabled": wallet.low_balance_alert_enabled,
                    "registered_email": user_email,
                    "current_balance_inr": wallet.balance_inr,
                    "is_low_balance": wallet.is_low_balance,
                },
                "error": None,
            }
        )
