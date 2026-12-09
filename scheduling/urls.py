"""URL patterns for scheduling time slot administration."""

from django.urls import path

from scheduling.views import SlotCreateView, SlotDeleteView, SlotManageView, SlotUpdateView

app_name = "scheduling"

urlpatterns = [
    path("", SlotManageView.as_view(), name="manage"),
    path("new/", SlotCreateView.as_view(), name="slot_create"),
    path("<int:pk>/edit/", SlotUpdateView.as_view(), name="slot_update"),
    path("<int:pk>/delete/", SlotDeleteView.as_view(), name="slot_delete"),
]
