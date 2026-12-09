"""Write operations for demo payments, pay-at-lab, and idempotent settlement."""

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from booking.models import Appointment
from core.choices import AppointmentStatus, PaymentMode, PaymentStatus
from core.exceptions import InvalidTransition, PaymentMismatch
from payments.models import Payment

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PaymentPayload:
    """Bundled inputs for recording an appointment payment."""

    appointment: Appointment
    amount: Decimal
    mode: str
    idempotency_key: str


def record_payment(payload: PaymentPayload) -> Payment:
    """Record or idempotently replay a payment matching appointment total."""
    with transaction.atomic():
        existing_by_key = Payment.objects.filter(idempotency_key=payload.idempotency_key).first()
        if existing_by_key is not None:
            return existing_by_key

        appointment = Appointment.objects.select_for_update().get(pk=payload.appointment.pk)
        if appointment.status == AppointmentStatus.CANCELLED:
            raise InvalidTransition("Cannot pay for a cancelled appointment.")
        if Decimal(payload.amount) != appointment.total_amount:
            raise PaymentMismatch("Payment amount does not match the total.")

        existing_for_appt = Payment.objects.filter(appointment=appointment).first()
        if existing_for_appt is not None:
            if existing_for_appt.status == PaymentStatus.PAID:
                return existing_for_appt
            existing_for_appt.mode = payload.mode
            existing_for_appt.idempotency_key = payload.idempotency_key
            if payload.mode == PaymentMode.ONLINE_DEMO:
                existing_for_appt.status = PaymentStatus.PAID
                existing_for_appt.paid_at = timezone.now()
            existing_for_appt.save(update_fields=["mode", "idempotency_key", "status", "paid_at"])
            return existing_for_appt

        is_online = payload.mode == PaymentMode.ONLINE_DEMO
        payment = Payment.objects.create(
            appointment=appointment,
            amount=appointment.total_amount,
            mode=payload.mode,
            status=PaymentStatus.PAID if is_online else PaymentStatus.PENDING,
            idempotency_key=payload.idempotency_key,
            paid_at=timezone.now() if is_online else None,
        )
        logger.info(
            "Payment recorded appointment_id=%s payment_id=%s status=%s",
            appointment.pk,
            payment.pk,
            payment.status,
        )
        return payment


def settle_pay_at_lab(appointment: Appointment) -> Payment:
    """Mark a pending pay-at-lab payment as PAID when collected at the desk."""
    with transaction.atomic():
        payment = Payment.objects.select_for_update().get(appointment=appointment)
        if payment.status == PaymentStatus.PAID:
            return payment
        payment.status = PaymentStatus.PAID
        payment.paid_at = timezone.now()
        payment.save(update_fields=["status", "paid_at"])
        logger.info("Pay-at-lab settled appointment_id=%s", appointment.pk)
        return payment
