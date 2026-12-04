from django.urls import path

from apps.delivery.views import SmsIndiaHubCallbackView

app_name = "delivery"

urlpatterns = [
    path("callbacks/smsindiahub/", SmsIndiaHubCallbackView.as_view(), name="callback-smsindiahub"),
]
