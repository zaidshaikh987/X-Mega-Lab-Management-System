"""Thin view for patient appointment feedback submission."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import FormView

from booking.selectors import get_appointment_for_actor
from core.choices import Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from feedback.forms import FeedbackForm
from feedback.services import submit_feedback


class FeedbackCreateView(RoleRequiredMixin, FormView):
    """Allow a patient to rate and comment on their completed or report-ready visit."""

    required_roles = (Role.PATIENT,)
    template_name = "feedback/create.html"
    form_class = FeedbackForm

    def dispatch(self, request, *args, **kwargs):
        """Load and verify patient ownership of the target appointment."""
        if request.user.is_authenticated and (
            request.user.is_superuser or getattr(request.user, "role", None) in self.required_roles
        ):
            self.appointment = get_appointment_for_actor(
                self.kwargs["appointment_pk"],
                request.user,
            )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Include appointment in template context."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        return context

    def form_valid(self, form):
        """Submit feedback via service layer and redirect to appointment detail."""
        cleaned = form.cleaned_data
        try:
            submit_feedback(
                self.appointment,
                self.request.user,
                cleaned["rating"],
                cleaned.get("comments", ""),
            )
            messages.success(self.request, "Thank you for your feedback.")
        except AppError as exc:
            messages.error(self.request, str(exc))
        return redirect("booking:detail", pk=self.appointment.pk)
