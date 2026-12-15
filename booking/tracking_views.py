"""Thin views for QR sample tracking, staff lookup, and home collection dispatch."""

from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone
from django.views.generic import FormView, TemplateView

from booking.forms import HomeCollectionAssignForm, SampleLookupForm
from booking.selectors import (
    find_appointment_by_code,
    get_appointment_by_pk_or_404,
    get_appointment_by_token_for_actor,
)
from booking.tracking import (
    HomeAssignmentPayload,
    assign_home_collection,
    build_appointment_qr_svg,
    build_lifecycle_steps,
)
from core.choices import Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin


class AppointmentTrackView(RoleRequiredMixin, TemplateView):
    """Authorized QR target page displaying full sample lifecycle and home dispatch ETA."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)
    template_name = "booking/track.html"

    def get_context_data(self, **kwargs):
        """Resolve appointment by QR tracking_token enforcing owner/staff RBAC."""
        context = super().get_context_data(**kwargs)
        appointment = get_appointment_by_token_for_actor(
            self.kwargs["token"],
            self.request.user,
        )
        user_role = getattr(self.request.user, "role", None)
        context.update(
            {
                "appointment": appointment,
                "qr_svg": build_appointment_qr_svg(appointment, self.request),
                "lifecycle_steps": build_lifecycle_steps(appointment),
                "tracking_events": appointment.events.all(),
                "is_staff_viewer": self.request.user.is_superuser
                or user_role in (Role.STAFF, Role.ADMIN),
            }
        )
        return context


class StaffSampleLookupView(RoleRequiredMixin, FormView):
    """Allow staff to look up any sample by sample code or scanned QR token."""

    required_roles = (Role.STAFF, Role.ADMIN)
    template_name = "staff/scan.html"
    form_class = SampleLookupForm

    def form_valid(self, form):
        """Resolve sample code or token and redirect to its lifecycle tracker."""
        match = find_appointment_by_code(form.cleaned_data["code"])
        if match is None:
            form.add_error("code", "No appointment matches that sample code or QR link.")
            return self.form_invalid(form)
        return redirect("booking:track", token=match.tracking_token)


class StaffAssignHomeCollectionView(RoleRequiredMixin, FormView):
    """Allow staff to assign a phlebotomist and ETA to a home-collection booking."""

    required_roles = (Role.STAFF, Role.ADMIN)
    template_name = "staff/assign_home.html"
    form_class = HomeCollectionAssignForm

    def dispatch(self, request, *args, **kwargs):
        """Load target appointment once authorized."""
        if request.user.is_authenticated and (
            request.user.is_superuser or getattr(request.user, "role", None) in self.required_roles
        ):
            self.appointment = get_appointment_by_pk_or_404(self.kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        """Pre-populate assigned staff and ETA if previously set."""
        return {
            "assigned_staff": self.appointment.assigned_staff_id,
            "estimated_arrival": (
                timezone.localtime(self.appointment.estimated_arrival).strftime("%Y-%m-%dT%H:%M")
                if self.appointment.estimated_arrival
                else ""
            ),
        }

    def get_context_data(self, **kwargs):
        """Provide appointment summary alongside dispatch form."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        return context

    def form_valid(self, form):
        """Assign phlebotomist and log home dispatch tracking milestone."""
        cleaned = form.cleaned_data
        try:
            assign_home_collection(
                HomeAssignmentPayload(
                    appointment=self.appointment,
                    staff=cleaned["assigned_staff"],
                    estimated_arrival=cleaned.get("estimated_arrival"),
                    note=cleaned.get("note", ""),
                    actor_user=self.request.user,
                )
            )
            messages.success(self.request, "Home collection phlebotomist assigned.")
            return redirect("booking:track", token=self.appointment.tracking_token)
        except AppError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
