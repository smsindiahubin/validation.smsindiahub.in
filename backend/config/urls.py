from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from common.health import health_liveness, health_readiness

urlpatterns = [
    # Administration
    path("admin/", admin.site.urls),
    # Health & Readiness Checks
    path("api/health/", health_liveness, name="health-liveness"),
    path("api/health/ready/", health_readiness, name="health-readiness"),
    # Public API v1 Endpoints
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/accounts/", include("apps.accounts.urls")),
    path("api/v1/api-keys/", include("apps.api_keys.urls")),
    path("api/v1/wallet/", include("apps.wallet.urls")),
    path("api/v1/pricing/", include("apps.pricing.urls")),
    path("api/v1/otp/", include("apps.otp.urls")),
    path("api/v1/delivery/", include("apps.delivery.urls")),
    path("api/v1/providers/", include("apps.providers.urls")),
    path("api/v1/telephony/", include("apps.telephony.urls")),
    path("api/v1/admin/telephony/", include("apps.telephony.admin_urls")),
    path("api/v1/admin/customers/", include("apps.accounts.admin_urls")),
    path("api/v1/templates/", include("apps.templates.urls")),
    path("api/v1/reports/", include("apps.reporting.urls")),
    path("api/v1/audit/", include("apps.audit.urls")),
    # OpenAPI 3 Schema & Swagger UI
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
