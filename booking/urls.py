"""URL routes for the 4-step booking wizard and appointment details."""

from django.urls import path

from booking.tracking_views import AppointmentTrackView
from booking.views import (
    AppointmentCancelView,
    AppointmentDetailView,
    BookingAddItemView,
    BookingStep1TestsView,
    BookingStep2SlotView,
    BookingStep3ReviewView,
)

app_name = "booking"

urlpatterns = [
    path("", BookingStep1TestsView.as_view(), name="step1"),
    path("cart/add/", BookingAddItemView.as_view(), name="cart_add"),
    path("step-2/", BookingStep2SlotView.as_view(), name="step2"),
    path("step-3/", BookingStep3ReviewView.as_view(), name="step3"),
    path("track/<uuid:token>/", AppointmentTrackView.as_view(), name="track"),
    path("<int:pk>/", AppointmentDetailView.as_view(), name="detail"),
    path("<int:pk>/cancel/", AppointmentCancelView.as_view(), name="cancel"),
]
