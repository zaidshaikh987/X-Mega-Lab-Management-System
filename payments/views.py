"""Thin views for Step 4 gateway checkout, transaction history, and PDF receipts."""

import uuid
from io import BytesIO

from django.contrib import messages
from django.http import FileResponse
from django.shortcuts import redirect
from django.views import View
from django.views.generic import FormView, TemplateView

from accounts.selectors import get_patient_for_user
from booking.selectors import get_appointment_for_actor
from core.choices import GatewayMethod, PaymentStatus, Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from payments.forms import PaymentCheckoutForm
from payments.pdf import generate_receipt_pdf
from payments.selectors import list_payments_for_patient
from payments.services import PaymentPayload, record_payment


class PaymentCheckoutView(RoleRequiredMixin, FormView):
    """Step 4 of booking wizard: process sandbox online gateway or pay-at-lab."""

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
        return {"idempotency_key": uuid.uuid4().hex, "gateway_method": GatewayMethod.UPI}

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
                    gateway_method=cleaned.get("gateway_method") or GatewayMethod.UPI,
                    gateway_note=cleaned.get("gateway_note", ""),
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


class PaymentReceiptPdfView(RoleRequiredMixin, View):
    """Stream downloadable A4 PDF receipt for appointment owner or lab staff."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)

    def get(self, request, appointment_pk: int):
        """Render and download payment receipt PDF."""
        appointment = get_appointment_for_actor(appointment_pk, request.user)
        payment = getattr(appointment, "payment", None)
        pdf_bytes = generate_receipt_pdf(appointment, payment)
        return FileResponse(
            BytesIO(pdf_bytes),
            as_attachment=True,
            filename=f"receipt-appointment-{appointment.pk}.pdf",
            content_type="application/pdf",
        )


class PatientPaymentHistoryView(RoleRequiredMixin, TemplateView):
    """List transaction history, status, and receipts for the signed-in patient."""

    required_roles = (Role.PATIENT,)
    template_name = "payments/history.html"

    def get_context_data(self, **kwargs):
        """Load patient payments sorted newest first."""
        context = super().get_context_data(**kwargs)
        patient = get_patient_for_user(self.request.user)
        context["payments"] = list_payments_for_patient(patient) if patient else []
        return context
