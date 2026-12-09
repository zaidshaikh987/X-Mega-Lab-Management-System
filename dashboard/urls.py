"""URL routes for the administrator dashboard."""

from django.urls import path

from dashboard.views import (
    DashboardIndexView,
    DashboardPatientsView,
    DashboardTogglePatientView,
)

app_name = "dashboard"

urlpatterns = [
    path("", DashboardIndexView.as_view(), name="index"),
    path("patients/", DashboardPatientsView.as_view(), name="patients"),
    path(
        "patients/<int:pk>/toggle/",
        DashboardTogglePatientView.as_view(),
        name="toggle_patient_active",
    ),
]
