"""Thin staff console views for daily queue, QR lookup, dispatch, and transitions."""

from datetime import date
from urllib.parse import urlsplit

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import FormView, TemplateView

from booking.forms import RescheduleSlotForm
from booking.selectors import (
    get_appointment_by_pk_or_404,
    list_staff_appointments,
)
from booking.services import (
    collect_sample,
    complete_appointment,
    confirm_appointment,
    reschedule_appointment,
    start_processing,
)
from core.choices import AppointmentStatus, CollectionType, Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from payments.services import settle_pay_at_lab


def _parse_filter_date(raw_date: str | None) -> date | None:
    """Parse optional ISO date string from query parameters safely."""
    if not raw_date:
        return None
    try:
        return date.fromisoformat(raw_date)
    except ValueError:
        return None


def _staff_redirect_target(request) -> str:
    """Return safe staff queue, tracking page, or payment referer preserving filters."""
    queue_path = reverse("staff:queue")
    allowed_paths = {queue_path, reverse("dashboard:payments")}
    referer = request.META.get("HTTP_REFERER", "")
    if referer and url_has_allowed_host_and_scheme(referer, allowed_hosts={request.get_host()}):
        ref_path = urlsplit(referer).path
        if ref_path in allowed_paths or ref_path.startswith("/booking/track/"):
            return referer
    return queue_path


def _summarize_queue_counts(appointments) -> dict[str, int]:
    """Count loaded queue appointments by stage and collection mode."""
    rows = list(appointments)
    return {
        "total": len(rows),
        "booked": sum(1 for a in rows if a.status == AppointmentStatus.BOOKED),
        "confirmed": sum(1 for a in rows if a.status == AppointmentStatus.CONFIRMED),
        "processing": sum(1 for a in rows if a.status == AppointmentStatus.PROCESSING),
        "ready": sum(1 for a in rows if a.status == AppointmentStatus.REPORT_READY),
        "home": sum(1 for a in rows if a.collection_type == CollectionType.HOME_COLLECTION),
    }


class StaffQueueView(RoleRequiredMixin, TemplateView):
    """Daily laboratory appointment queue for staff and admins."""

    required_roles = (Role.STAFF, Role.ADMIN)
    template_name = "staff/queue.html"

    def get_context_data(self, **kwargs):
        """Load filtered appointment queue defaulting to today's schedule."""
        context = super().get_context_data(**kwargs)
        show_all = self.request.GET.get("all") == "1"
        if show_all:
            raw_date = ""
            selected_date = None
        elif "date" in self.request.GET:
            raw_date = self.request.GET.get("date", "")
            selected_date = _parse_filter_date(raw_date)
        else:
            selected_date = timezone.localdate()
            raw_date = selected_date.isoformat()
        selected_status = self.request.GET.get("status", "").strip()
        appointments = list_staff_appointments(slot_date=selected_date, status=selected_status)
        context.update(
            {
                "appointments": appointments,
                "queue_counts": _summarize_queue_counts(appointments),
                "selected_date": raw_date,
                "selected_status": selected_status,
                "status_choices": AppointmentStatus.choices,
                "showing_all": show_all,
            }
        )
        return context


class _BaseStaffTransitionView(RoleRequiredMixin, View):
    """Shared base POST handler executing a single booking transition helper."""

    required_roles = (Role.STAFF, Role.ADMIN)
    http_method_names = ["post"]
    transition_fn = None
    success_message = "Appointment updated."

    def post(self, request, pk: int):
        """Run the configured transition service on appointment pk."""
        appointment = get_appointment_by_pk_or_404(pk)
        try:
            self.__class__.transition_fn(appointment, actor=request.user)
            messages.success(request, self.success_message)
        except AppError as exc:
            messages.error(request, str(exc))
        return redirect(_staff_redirect_target(request))


class StaffConfirmView(_BaseStaffTransitionView):
    """Confirm a booked appointment."""

    transition_fn = staticmethod(confirm_appointment)
    success_message = "Appointment confirmed."


class StaffCollectSampleView(_BaseStaffTransitionView):
    """Record sample collection for a confirmed appointment."""

    transition_fn = staticmethod(collect_sample)
    success_message = "Sample collected."


class StaffStartProcessingView(_BaseStaffTransitionView):
    """Move a collected sample into laboratory processing."""

    transition_fn = staticmethod(start_processing)
    success_message = "Sample processing started."


class StaffCompleteView(_BaseStaffTransitionView):
    """Mark a report-ready appointment as completed."""

    transition_fn = staticmethod(complete_appointment)
    success_message = "Appointment completed."


class StaffSettlePaymentView(RoleRequiredMixin, View):
    """Settle a pending pay-at-lab payment at the lab desk."""

    required_roles = (Role.STAFF, Role.ADMIN)
    http_method_names = ["post"]

    def post(self, request, pk: int):
        """Mark pay-at-lab payment as PAID."""
        appointment = get_appointment_by_pk_or_404(pk)
        settle_pay_at_lab(appointment)
        messages.success(request, "Pay-at-lab payment marked paid.")
        return redirect(_staff_redirect_target(request))


class StaffRescheduleView(RoleRequiredMixin, FormView):
    """Allow staff to move an appointment to another open time slot."""

    required_roles = (Role.STAFF, Role.ADMIN)
    template_name = "staff/reschedule.html"
    form_class = RescheduleSlotForm

    def dispatch(self, request, *args, **kwargs):
        """Load target appointment once authorized."""
        if request.user.is_authenticated and (
            request.user.is_superuser or getattr(request.user, "role", None) in self.required_roles
        ):
            self.appointment = get_appointment_by_pk_or_404(self.kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Include current appointment details for staff review."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        return context

    def form_valid(self, form):
        """Reschedule via service layer checking new slot capacity."""
        try:
            reschedule_appointment(
                self.appointment,
                form.cleaned_data["slot"].pk,
                actor=self.request.user,
            )
            messages.success(self.request, "Appointment rescheduled.")
            return redirect("staff:queue")
        except AppError as exc:
            form.add_error(None, str(exc))
            return self.form_invalid(form)
