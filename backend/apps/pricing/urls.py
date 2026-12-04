from django.urls import path

from apps.pricing.views import PricingRatesView

app_name = "pricing"

urlpatterns = [
    path("rates/", PricingRatesView.as_view(), name="pricing-rates"),
]
