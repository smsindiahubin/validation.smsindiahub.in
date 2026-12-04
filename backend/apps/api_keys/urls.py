from django.urls import path

from apps.api_keys.views import (
    ApiKeyListCreateView,
    ApiKeyRegenerateView,
    ApiKeyRevokeView,
    TenantIpRuleDetailView,
    TenantIpRuleListCreateView,
)

urlpatterns = [
    path("", ApiKeyListCreateView.as_view(), name="api-key-list-create"),
    path("regenerate/", ApiKeyRegenerateView.as_view(), name="api-key-regenerate-latest"),
    path("<uuid:key_id>/regenerate/", ApiKeyRegenerateView.as_view(), name="api-key-regenerate"),
    path("<uuid:key_id>/revoke/", ApiKeyRevokeView.as_view(), name="api-key-revoke"),
    path("ip-rules/", TenantIpRuleListCreateView.as_view(), name="tenant-ip-rules"),
    path("ip-rules/<uuid:rule_id>/", TenantIpRuleDetailView.as_view(), name="tenant-ip-rule-detail"),
]
