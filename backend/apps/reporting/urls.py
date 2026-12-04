from django.urls import path

from apps.reporting.views import (
    ActivityExportView,
    DeliveryReportView,
    TransactionReportListView,
    UsageReportView,
)

urlpatterns = [
    path("usage/", UsageReportView.as_view(), name="report-usage"),
    path("delivery/", DeliveryReportView.as_view(), name="report-delivery"),
    path("transactions/", TransactionReportListView.as_view(), name="report-transactions"),
    path("export/", ActivityExportView.as_view(), name="report-export"),
]
