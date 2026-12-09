"""Thin views for Step 4 payment checkout and printable receipts."""

import uuid

from django.contrib import messages
from django.shortcuts import redirect
from django.views.generic import FormView, TemplateView

from booking.selectors import get_appointment_for_actor
from core.choices import PaymentStatus, Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from payments.forms import PaymentCheckoutForm
from payments.services import PaymentPayload, record_payment


class PaymentCheckoutView(RoleRequiredMixin, FormView):
    """Step 4 of booking wizard: process demo online payment or pay-at-lab."""

    required_roles = (Role.PATIENT, Role.ADMIN)
    template_name = "payments/checkout.html"
    form_class = PaymentCheckoutForm

    def dispatch(self, request, *args, **kwargs):
        """Load scoped appointment and redirect to receipt if already paid."""
        if request.user.is_authenticated:
            self.appointment = get_appointment_for_actor(
                self.kwargs["appointment_pk"],
                request.user,
            )
            payment = getattr(self.appointment, "payment", None)
            if payment is not None and payment.status == PaymentStatus.PAID:
                return redirect("payments:receipt", appointment_pk=self.appointment.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        """Supply a fresh idempotency key per checkout form render."""
        return {"idempotency_key": uuid.uuid4().hex}

    def get_context_data(self, **kwargs):
        """Attach appointment summary to template context."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        return context

    def form_valid(self, form):
        """Record payment idempotently and redirect to receipt."""
        cleaned = form.cleaned_data
        try:
            record_payment(
                PaymentPayload(
                    appointment=self.appointment,
                    amount=self.appointment.total_amount,
                    mode=cleaned["mode"],
                    idempotency_key=cleaned["idempotency_key"],
                )
            )
        except AppError as exc:
            messages.error(self.request, str(exc))
            return redirect("booking:detail", pk=self.appointment.pk)
        messages.success(self.request, "Payment details saved.")
        return redirect("payments:receipt", appointment_pk=self.appointment.pk)


class PaymentReceiptView(RoleRequiredMixin, TemplateView):
    """Display printable receipt for appointment owner or lab staff."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)
    template_name = "payments/receipt.html"

    def get_context_data(self, **kwargs):
        """Load appointment and payment enforcing owner/staff access."""
        context = super().get_context_data(**kwargs)
        appointment = get_appointment_for_actor(self.kwargs["appointment_pk"], self.request.user)
        context["appointment"] = appointment
        context["payment"] = getattr(appointment, "payment", None)
        return context
