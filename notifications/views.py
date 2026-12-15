"""Thin views for viewing Email/SMS notification history and sending reminders."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views import View
from django.views.generic import TemplateView

from core.choices import Role
from core.mixins import RoleRequiredMixin
from notifications.selectors import list_notifications_for_user
from notifications.services import send_upcoming_appointment_reminders


class NotificationListView(RoleRequiredMixin, TemplateView):
    """Display delivered Email and SMS notification alerts for the current account."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)
    template_name = "notifications/list.html"

    def get_context_data(self, **kwargs):
        """Load Email and SMS notifications scoped to the signed-in user."""
        context = super().get_context_data(**kwargs)
        context["notifications"] = list_notifications_for_user(self.request.user)
        return context


class SendUpcomingRemindersView(RoleRequiredMixin, View):
    """Allow staff or admin to dispatch automated 24h visit reminders manually."""

    required_roles = (Role.STAFF, Role.ADMIN)
    http_method_names = ["post"]

    def post(self, request):
        """Send upcoming appointment Email and SMS reminders cleanly."""
        sent_count = send_upcoming_appointment_reminders(hours_ahead=24)
        messages.success(request, f"Dispatched {sent_count} upcoming appointment reminder(s).")
        return redirect("staff:queue")
