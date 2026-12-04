from django.urls import path

from apps.audit.views import AuditLogListView, RetentionPurgeView, SupportTraceView

urlpatterns = [
    path("logs/", AuditLogListView.as_view(), name="audit-log-list"),
    path("trace/<uuid:request_id>/", SupportTraceView.as_view(), name="audit-support-trace"),
    path("retention/purge/", RetentionPurgeView.as_view(), name="audit-retention-purge"),
]
