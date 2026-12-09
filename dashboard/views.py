"""Thin administrator dashboard views for KPI summaries and patient accounts."""

from datetime import date

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import TemplateView

from accounts.selectors import get_patient_queryset
from accounts.services import toggle_patient_active
from core.choices import Role
from core.mixins import RoleRequiredMixin
from dashboard.selectors import build_dashboard_summary, list_patients_for_admin


def _parse_date_param(raw_date: str | None) -> date:
    """Parse optional ISO date query parameter or fall back to today."""
    if raw_date:
        try:
            return date.fromisoformat(raw_date)
        except ValueError:
            pass
    return date.today()


def _parse_rating_param(raw_rating: str | None) -> int | None:
    """Parse optional 1-to-5 rating query parameter safely."""
    if raw_rating and raw_rating.isdigit():
        parsed = int(raw_rating)
        if 1 <= parsed <= 5:
            return parsed
    return None


class DashboardIndexView(RoleRequiredMixin, TemplateView):
    """Display daily bookings, paid revenue, top tests, and filtered feedback."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        """Populate typed dashboard analytics for the requested date and rating."""
        context = super().get_context_data(**kwargs)
        target_date = _parse_date_param(self.request.GET.get("date"))
        selected_rating = _parse_rating_param(self.request.GET.get("rating"))
        summary = build_dashboard_summary(target_date, rating=selected_rating)
        context.update(
            {
                "summary": summary,
                "daily_bookings": summary.daily_bookings,
                "selected_date": target_date.isoformat(),
                "selected_rating": str(selected_rating) if selected_rating else "",
                "rating_options": [5, 4, 3, 2, 1],
            }
        )
        return context


class DashboardPatientsView(RoleRequiredMixin, TemplateView):
    """List registered patients and allow account activation/deactivation."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/patients.html"

    def get_context_data(self, **kwargs):
        """Provide patient list with preloaded user status."""
        context = super().get_context_data(**kwargs)
        context["patients"] = list_patients_for_admin()
        return context


class DashboardTogglePatientView(RoleRequiredMixin, View):
    """Deactivate or reactivate a patient account via POST."""

    required_roles = (Role.ADMIN,)
    http_method_names = ["post"]

    def post(self, request, pk: int):
        """Toggle target patient's is_active flag and redirect back."""
        patient = get_object_or_404(get_patient_queryset(), pk=pk)
        updated = toggle_patient_active(patient)
        state = "activated" if updated.user.is_active else "deactivated"
        messages.success(request, f"Patient account {state}.")
        return redirect("dashboard:patients")
