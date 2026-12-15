"""URL routes for the laboratory staff console."""

from django.urls import path

from booking.staff_views import (
    StaffCollectSampleView,
    StaffCompleteView,
    StaffConfirmView,
    StaffQueueView,
    StaffRescheduleView,
    StaffSettlePaymentView,
    StaffStartProcessingView,
)
from booking.tracking_views import StaffAssignHomeCollectionView, StaffSampleLookupView

app_name = "staff"

urlpatterns = [
    path("", StaffQueueView.as_view(), name="queue"),
    path("track/", StaffSampleLookupView.as_view(), name="scan"),
    path("appointments/<int:pk>/confirm/", StaffConfirmView.as_view(), name="confirm"),
    path("appointments/<int:pk>/collect/", StaffCollectSampleView.as_view(), name="collect_sample"),
    path(
        "appointments/<int:pk>/process/",
        StaffStartProcessingView.as_view(),
        name="start_processing",
    ),
    path("appointments/<int:pk>/complete/", StaffCompleteView.as_view(), name="complete"),
    path("appointments/<int:pk>/reschedule/", StaffRescheduleView.as_view(), name="reschedule"),
    path(
        "appointments/<int:pk>/assign-home/",
        StaffAssignHomeCollectionView.as_view(),
        name="assign_home_collection",
    ),
    path(
        "appointments/<int:pk>/settle-payment/",
        StaffSettlePaymentView.as_view(),
        name="settle_payment",
    ),
]
