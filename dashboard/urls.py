"""URL routes for the administrator dashboard."""

from django.urls import path

from dashboard.views import (
    DashboardIndexView,
    DashboardPatientsView,
    DashboardPaymentsView,
    DashboardRevenueExportView,
    DashboardStaffCreateView,
    DashboardStaffView,
    DashboardTogglePatientView,
    DashboardToggleStaffView,
)

app_name = "dashboard"

urlpatterns = [
    path("", DashboardIndexView.as_view(), name="index"),
    path("export/revenue.csv", DashboardRevenueExportView.as_view(), name="revenue_export"),
    path("patients/", DashboardPatientsView.as_view(), name="patients"),
    path(
        "patients/<int:pk>/toggle/",
        DashboardTogglePatientView.as_view(),
        name="toggle_patient_active",
    ),
    path("staff/", DashboardStaffView.as_view(), name="staff"),
    path("staff/new/", DashboardStaffCreateView.as_view(), name="staff_create"),
    path(
        "staff/<int:pk>/toggle/",
        DashboardToggleStaffView.as_view(),
        name="toggle_staff_active",
    ),
    path("payments/", DashboardPaymentsView.as_view(), name="payments"),
]
