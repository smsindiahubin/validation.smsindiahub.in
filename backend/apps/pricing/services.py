from django.utils import timezone

from apps.pricing.models import (
    AppliedPriceSnapshot,
    ChannelType,
    ResolutionTier,
    ServicePrice,
)
from common.exceptions import PriceNotConfiguredException


class PricingService:
    """
    Hierarchical, version-aware pricing resolution service.
    Resolution order:
    1. Tenant override (Customer-specific price)
    2. Reseller parent price (if tenant belongs to a reseller)
    3. Platform-wide default (tenant is NULL)
    """

    @classmethod
    def resolve_price(
        cls,
        tenant,
        channel: str,
        route: str = "DEFAULT",
        now=None,
    ) -> ServicePrice:
        if now is None:
            now = timezone.now()

        # 1. Customer-specific price
        customer_price = (
            ServicePrice.objects.filter(
                tenant=tenant,
                channel=channel,
                route=route,
                is_active=True,
                effective_from__lte=now,
            )
            .filter(models_Q_effective_to(now))
            .order_by("-effective_from", "-updated_at")
            .first()
        )
        if customer_price:
            return customer_price

        # 2. Reseller price (if customer is assigned to a reseller)
        if tenant.parent_reseller:
            reseller_price = (
                ServicePrice.objects.filter(
                    tenant=tenant.parent_reseller,
                    channel=channel,
                    route=route,
                    is_active=True,
                    effective_from__lte=now,
                )
                .filter(models_Q_effective_to(now))
                .order_by("-effective_from", "-updated_at")
                .first()
            )
            if reseller_price:
                return reseller_price

        # 3. Platform default price (tenant is NULL)
        platform_price = (
            ServicePrice.objects.filter(
                tenant__isnull=True,
                channel=channel,
                route=route,
                is_active=True,
                effective_from__lte=now,
            )
            .filter(models_Q_effective_to(now))
            .order_by("-effective_from", "-updated_at")
            .first()
        )
        if platform_price:
            return platform_price

        raise PriceNotConfiguredException(
            f"No active pricing configured for channel '{channel}' and route '{route}'."
        )

    @classmethod
    def create_snapshot(
        cls,
        tenant,
        channel: str,
        route: str = "DEFAULT",
    ) -> AppliedPriceSnapshot:
        """
        Resolves the applicable price for the tenant and creates an immutable AppliedPriceSnapshot.
        """
        now = timezone.now()
        service_price = cls.resolve_price(tenant, channel, route, now=now)

        if service_price.tenant_id == tenant.id:
            tier = ResolutionTier.CUSTOMER_OVERRIDE
        elif tenant.parent_reseller_id and service_price.tenant_id == tenant.parent_reseller_id:
            tier = ResolutionTier.RESELLER_RATE
        else:
            tier = ResolutionTier.PLATFORM_DEFAULT

        snapshot = AppliedPriceSnapshot.objects.create(
            service_price=service_price,
            tenant=tenant,
            channel=channel,
            route=route,
            unit=service_price.unit,
            purchase_price_paise=service_price.purchase_price_paise,
            selling_price_paise=service_price.selling_price_paise,
            currency=service_price.currency,
            resolution_tier=tier,
        )
        return snapshot


def models_Q_effective_to(now):
    from django.db.models import Q

    return Q(effective_to__isnull=True) | Q(effective_to__gt=now)
