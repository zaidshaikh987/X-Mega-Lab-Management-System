"""Write operations for sandbox gateway payments, pay-at-lab, and idempotent settlement."""

import logging
import uuid
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from booking.models import Appointment
from core.choices import AppointmentStatus, GatewayMethod, PaymentMode, PaymentStatus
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
    gateway_method: str = GatewayMethod.UPI
    gateway_note: str = ""


def _generate_transaction_ref() -> str:
    """Generate a unique sandbox/lab transaction reference identifier."""
    return f"CLB-TXN-{uuid.uuid4().hex[:10].upper()}"


def _resolve_gateway_method(mode: str, requested_method: str) -> str:
    """Normalize gateway method matching selected payment mode."""
    if mode == PaymentMode.PAY_AT_LAB:
        return GatewayMethod.CASH
    if requested_method and requested_method != GatewayMethod.CASH:
        return requested_method
    return GatewayMethod.UPI


def _update_existing_payment(existing: Payment, payload: PaymentPayload) -> Payment:
    """Return paid record or upgrade a pending pay-at-lab payment."""
    if existing.status == PaymentStatus.PAID:
        return existing
    method = _resolve_gateway_method(payload.mode, payload.gateway_method)
    existing.mode = payload.mode
    existing.gateway_method = method
    existing.gateway_note = payload.gateway_note.strip()
    existing.idempotency_key = payload.idempotency_key
    if payload.mode == PaymentMode.ONLINE_DEMO:
        existing.status = PaymentStatus.PAID
        existing.paid_at = timezone.now()
        if not existing.transaction_ref:
            existing.transaction_ref = _generate_transaction_ref()
    existing.save(
        update_fields=[
            "mode",
            "gateway_method",
            "gateway_note",
            "idempotency_key",
            "status",
            "paid_at",
            "transaction_ref",
        ]
    )
    return existing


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
            return _update_existing_payment(existing_for_appt, payload)

        is_online = payload.mode == PaymentMode.ONLINE_DEMO
        method = _resolve_gateway_method(payload.mode, payload.gateway_method)
        payment = Payment.objects.create(
            appointment=appointment,
            amount=appointment.total_amount,
            mode=payload.mode,
            gateway_method=method,
            gateway_note=payload.gateway_note.strip(),
            transaction_ref=_generate_transaction_ref() if is_online else None,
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
        if not payment.transaction_ref:
            payment.transaction_ref = _generate_transaction_ref()
        payment.save(update_fields=["status", "paid_at", "transaction_ref"])
        logger.info("Pay-at-lab settled appointment_id=%s", appointment.pk)
        return payment
