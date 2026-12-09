"""URL patterns for the accounts application."""

from django.urls import path

from accounts.views import (
    PatientEditView,
    PatientHistoryView,
    PatientLoginView,
    PatientLogoutView,
    PatientRegisterView,
    ProfileView,
)

app_name = "accounts"

urlpatterns = [
    path("register/", PatientRegisterView.as_view(), name="register"),
    path("login/", PatientLoginView.as_view(), name="login"),
    path("logout/", PatientLogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("patients/<int:pk>/edit/", PatientEditView.as_view(), name="patient_edit"),
    path("history/", PatientHistoryView.as_view(), name="history"),
]
