from django.urls import path
from apps.telephony.admin_views import (
    AdminNumberAssignView,
    AdminNumberManagementView,
    AdminNumberStatusView,
)

urlpatterns = [
    path("numbers/", AdminNumberManagementView.as_view(), name="admin-telephony-numbers-list"),
    path("numbers/<uuid:number_id>/assign/", AdminNumberAssignView.as_view(), name="admin-telephony-numbers-assign"),
    path("numbers/<uuid:number_id>/status/", AdminNumberStatusView.as_view(), name="admin-telephony-numbers-status"),
]
