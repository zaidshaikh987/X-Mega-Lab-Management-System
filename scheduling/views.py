"""Admin views for managing laboratory appointment time slots."""

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from core.choices import Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from scheduling.forms import TimeSlotForm
from scheduling.selectors import get_slot_or_404, list_slots
from scheduling.services import SlotPayload, delete_slot, save_slot


def _payload_from_form(form: TimeSlotForm) -> SlotPayload:
    """Convert validated TimeSlotForm fields into a SlotPayload."""
    cleaned = form.cleaned_data
    return SlotPayload(
        slot_date=cleaned["slot_date"],
        start_time=cleaned["start_time"],
        end_time=cleaned["end_time"],
        max_bookings=cleaned["max_bookings"],
        is_active=cleaned["is_active"],
    )


class SlotManageView(RoleRequiredMixin, TemplateView):
    """List all scheduled time slots with remaining capacity for admins."""

    required_roles = (Role.ADMIN,)
    template_name = "scheduling/manage.html"

    def get_context_data(self, **kwargs):
        """Provide slots ordered chronologically."""
        context = super().get_context_data(**kwargs)
        context["slots"] = list_slots(include_inactive=True)
        return context


class SlotCreateView(RoleRequiredMixin, CreateView):
    """Allow an administrator to open a new time slot."""

    required_roles = (Role.ADMIN,)
    form_class = TimeSlotForm
    template_name = "scheduling/slot_form.html"
    success_url = reverse_lazy("scheduling:manage")

    def form_valid(self, form):
        """Persist new time slot via scheduling service."""
        save_slot(_payload_from_form(form))
        messages.success(self.request, "Time slot created.")
        return redirect(self.success_url)


class SlotUpdateView(RoleRequiredMixin, UpdateView):
    """Allow an administrator to update an existing time slot."""

    required_roles = (Role.ADMIN,)
    form_class = TimeSlotForm
    template_name = "scheduling/slot_form.html"
    success_url = reverse_lazy("scheduling:manage")

    def get_object(self, queryset=None):
        """Fetch slot through selector."""
        return get_slot_or_404(self.kwargs["pk"])

    def form_valid(self, form):
        """Persist slot updates via scheduling service."""
        save_slot(_payload_from_form(form), instance=self.object)
        messages.success(self.request, "Time slot updated.")
        return redirect(self.success_url)


class SlotDeleteView(RoleRequiredMixin, DeleteView):
    """Allow an administrator to remove an unbooked time slot."""

    required_roles = (Role.ADMIN,)
    template_name = "scheduling/confirm_delete.html"
    success_url = reverse_lazy("scheduling:manage")

    def get_object(self, queryset=None):
        """Fetch slot through selector."""
        return get_slot_or_404(self.kwargs["pk"])

    def form_valid(self, form):
        """Delete slot safely or explain why it cannot be removed."""
        try:
            delete_slot(self.object)
            messages.success(self.request, "Time slot deleted.")
        except AppError as exc:
            messages.error(self.request, str(exc))
        return redirect(self.success_url)
