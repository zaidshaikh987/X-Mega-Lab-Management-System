"""Thin administrator dashboard views for KPI summaries, trends, and account admin."""

from datetime import date

from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import FormView, TemplateView

from accounts.forms import StaffCreationForm
from accounts.selectors import get_patient_queryset, get_staff_queryset
from accounts.services import (
    StaffCreationPayload,
    create_lab_staff,
    toggle_patient_active,
    toggle_staff_active,
)
from core.choices import PaymentMode, PaymentStatus, Role
from core.mixins import RoleRequiredMixin
from dashboard.analytics import export_revenue_csv
from dashboard.selectors import (
    build_dashboard_summary,
    list_patients_for_admin,
    list_payments_for_admin,
    list_staff_for_admin,
)


def _parse_date_param(raw_date: str | None) -> date:
    """Parse optional ISO date query parameter or fall back to today."""
    if raw_date:
        try:
            return date.fromisoformat(raw_date)
        except ValueError:
            pass
    return date.today()


def _parse_month_param(raw_month: str | None, fallback: date) -> tuple[int, int]:
    """Parse optional YYYY-MM month filter parameter or fall back to target date."""
    if raw_month and len(raw_month) == 7 and raw_month[4] == "-":
        try:
            year = int(raw_month[:4])
            month = int(raw_month[5:7])
            if 1 <= month <= 12:
                return year, month
        except ValueError:
            pass
    return fallback.year, fallback.month


def _parse_rating_param(raw_rating: str | None) -> int | None:
    """Parse optional 1-to-5 rating query parameter safely."""
    if raw_rating and raw_rating.isdigit():
        parsed = int(raw_rating)
        if 1 <= parsed <= 5:
            return parsed
    return None


class DashboardIndexView(RoleRequiredMixin, TemplateView):
    """Display daily & monthly bookings, revenue reports, trends, and feedback."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/index.html"

    def get_context_data(self, **kwargs):
        """Populate typed dashboard analytics for requested date, month, and rating."""
        context = super().get_context_data(**kwargs)
        target_date = _parse_date_param(self.request.GET.get("date"))
        yr, mo = _parse_month_param(self.request.GET.get("month"), target_date)
        selected_rating = _parse_rating_param(self.request.GET.get("rating"))
        summary = build_dashboard_summary(
            target_date,
            rating=selected_rating,
            month_year=(yr, mo),
        )
        context.update(
            {
                "summary": summary,
                "daily_bookings": summary.daily_bookings,
                "selected_date": target_date.isoformat(),
                "selected_month": f"{yr:04d}-{mo:02d}",
                "selected_rating": str(selected_rating) if selected_rating else "",
                "rating_options": [5, 4, 3, 2, 1],
            }
        )
        return context


class DashboardRevenueExportView(RoleRequiredMixin, View):
    """Export all payment records as downloadable CSV report for administrators."""

    required_roles = (Role.ADMIN,)

    def get(self, request):
        """Return CSV attachment containing itemized payment settlements."""
        csv_body = export_revenue_csv()
        response = HttpResponse(csv_body, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="citylab-revenue-report.csv"'
        return response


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


class DashboardStaffView(RoleRequiredMixin, TemplateView):
    """List laboratory staff accounts and allow activation toggling."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/staff.html"

    def get_context_data(self, **kwargs):
        """Provide lab staff list with linked user active states."""
        context = super().get_context_data(**kwargs)
        context["staff_members"] = list_staff_for_admin()
        return context


class DashboardStaffCreateView(RoleRequiredMixin, FormView):
    """Allow an administrator to onboard a new lab staff account."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/staff_form.html"
    form_class = StaffCreationForm

    def form_valid(self, form):
        """Create lab staff user and profile atomically."""
        cleaned = form.cleaned_data
        create_lab_staff(
            StaffCreationPayload(
                email=cleaned["email"],
                mobile=cleaned["mobile"],
                password=cleaned["password1"],
                designation=cleaned["designation"],
            )
        )
        messages.success(self.request, "Lab staff account created.")
        return redirect("dashboard:staff")


class DashboardToggleStaffView(RoleRequiredMixin, View):
    """Deactivate or reactivate a lab staff account via POST."""

    required_roles = (Role.ADMIN,)
    http_method_names = ["post"]

    def post(self, request, pk: int):
        """Toggle target staff user's is_active flag and redirect back."""
        lab_staff = get_object_or_404(get_staff_queryset(), pk=pk)
        updated = toggle_staff_active(lab_staff)
        state = "activated" if updated.user.is_active else "deactivated"
        messages.success(request, f"Lab staff account {state}.")
        return redirect("dashboard:staff")


class DashboardPaymentsView(RoleRequiredMixin, TemplateView):
    """Display filterable payment records for administrator review."""

    required_roles = (Role.ADMIN,)
    template_name = "dashboard/payments.html"

    def get_context_data(self, **kwargs):
        """Provide payment records filtered by optional status and mode."""
        context = super().get_context_data(**kwargs)
        selected_status = self.request.GET.get("status", "").strip()
        selected_mode = self.request.GET.get("mode", "").strip()
        context.update(
            {
                "payments": list_payments_for_admin(status=selected_status, mode=selected_mode),
                "selected_status": selected_status,
                "selected_mode": selected_mode,
                "status_choices": PaymentStatus.choices,
                "mode_choices": PaymentMode.choices,
            }
        )
        return context
