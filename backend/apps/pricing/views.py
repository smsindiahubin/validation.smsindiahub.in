from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import CsrfExemptSessionAuthentication
from apps.api_keys.authentication import ApiKeyAuthentication
from apps.pricing.models import ChannelType
from apps.pricing.services import PricingService
from apps.tenants.models import Tenant
from common.exceptions import AuthenticationRequiredException, PriceNotConfiguredException


class PricingRatesView(APIView):
    """
    GET /api/v1/pricing/rates/
    Returns the resolved rate card (in paise and INR) for all active verification channels for the authenticated tenant.
    If tenant has custom rates set by Admin, returns those custom rates (is_custom = True).
    Otherwise returns platform default rates (is_custom = False).
    """

    authentication_classes = [ApiKeyAuthentication, CsrfExemptSessionAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def resolve_tenant(self, request):
        user = getattr(request, "user", None)
        api_key = getattr(request, "api_key", None)

        if getattr(request, "tenant", None):
            return request.tenant
        if api_key and getattr(api_key, "tenant", None):
            return api_key.tenant
        if user and user.is_authenticated:
            if getattr(user, "tenant", None):
                return user.tenant
            if getattr(user, "is_super_admin", False):
                tenant_id = request.query_params.get("tenant_id") or request.headers.get("X-Tenant-Id")
                if tenant_id:
                    t = Tenant.objects.filter(pk=tenant_id).first()
                    if t:
                        return t
                raise PermissionDenied("Super Admin must specify a valid customer tenant_id.")

        raise AuthenticationRequiredException("Authenticated identity has no associated customer tenant.")

    def get(self, request):
        tenant = self.resolve_tenant(request)
        rates = []

        for channel_choice in ChannelType.choices:
            channel = channel_choice[0]
            try:
                price = PricingService.resolve_price(tenant, channel=channel)
                rates.append(
                    {
                        "channel": channel,
                        "channel_display": channel_choice[1],
                        "selling_price_paise": price.selling_price_paise,
                        "selling_price_inr": f"{price.selling_price_paise / 100:.2f}",
                        "unit": price.unit,
                        "currency": price.currency,
                        "is_custom": price.tenant_id == tenant.id,
                    }
                )
            except PriceNotConfiguredException:
                rates.append(
                    {
                        "channel": channel,
                        "channel_display": channel_choice[1],
                        "selling_price_paise": None,
                        "selling_price_inr": None,
                        "unit": None,
                        "currency": "INR",
                        "is_custom": False,
                    }
                )

        return Response(
            {
                "status": "success",
                "data": {
                    "tenant_id": str(tenant.id),
                    "company_name": tenant.company_name or tenant.name,
                    "rates": rates,
                },
                "error": None,
            }
        )
