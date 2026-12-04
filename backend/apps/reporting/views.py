from django.http import HttpResponse
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.api_keys.models import ApiKeyScope
from apps.api_keys.permissions import HasScope
from apps.api_keys.views import resolve_tenant
from apps.reporting.services import ReportingService


class UsageReportView(APIView):
    """
    Get aggregated OTP volume, verification success rate, and financial spend.
    Strictly scoped to authenticated tenant.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request):
        tenant = resolve_tenant(request)
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        days = request.query_params.get("days")
        channel = request.query_params.get("channel")

        summary = ReportingService.get_tenant_usage_summary(
            tenant=tenant,
            start_date=start_date,
            end_date=end_date,
            days=days,
            channel=channel,
        )

        return Response(
            {
                "status": "success",
                "data": summary,
                "error": None,
            }
        )


class DeliveryReportView(APIView):
    """
    Get message delivery attempts, provider status breakdown, and delivery performance metrics.
    Strictly scoped to authenticated tenant.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request):
        tenant = resolve_tenant(request)
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        days = request.query_params.get("days")

        summary = ReportingService.get_tenant_delivery_summary(
            tenant=tenant,
            start_date=start_date,
            end_date=end_date,
            days=days,
        )

        return Response(
            {
                "status": "success",
                "data": summary,
                "error": None,
            }
        )


class ActivityExportView(APIView):
    """
    Last 3 months (90 days) CSV export of verification activity.
    Strictly scoped to authenticated tenant.
    Redacts HMAC digests and sensitive secrets.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request):
        tenant = resolve_tenant(request)
        try:
            days = int(request.query_params.get("days", 90))
        except (TypeError, ValueError):
            days = 90
        days = max(1, min(days, 90))

        raw_limit = request.query_params.get("limit")
        max_rows = None
        if raw_limit is not None and str(raw_limit).strip() != "":
            try:
                parsed = int(raw_limit)
                if parsed > 0:
                    max_rows = parsed
            except (TypeError, ValueError):
                max_rows = None

        channel = request.query_params.get("channel")
        csv_content = ReportingService.export_activity_csv(
            tenant=tenant,
            days=days,
            max_rows=max_rows,
            channel=channel,
        )

        response = HttpResponse(csv_content, content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="otp_activity_last_3_months.csv"'
        return response


class TransactionReportListView(APIView):
    """
    GET /api/v1/reports/transactions/
    Itemized per-service transactions (SMS, WHATSAPP, VOICE, EMAIL, MISSED_CALL)
    with the exact deduction amount charged per request.
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated, HasScope(ApiKeyScope.REPORTS_READ)]

    def get(self, request):
        tenant = resolve_tenant(request)
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        days = request.query_params.get("days")
        channel = request.query_params.get("channel", "ALL")
        try:
            limit = max(1, min(int(request.query_params.get("limit", 100)), 250))
        except (TypeError, ValueError):
            limit = 100

        rows = ReportingService.get_tenant_transactions(
            tenant=tenant,
            channel=channel,
            start_date=start_date,
            end_date=end_date,
            days=days,
            limit=limit,
        )
        return Response(
            {
                "status": "success",
                "data": {
                    "count": len(rows),
                    "transactions": rows,
                },
                "error": None,
            }
        )
