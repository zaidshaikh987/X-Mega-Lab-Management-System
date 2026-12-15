"""Write operations enforcing booking invariants, row locks, and status transitions."""

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.apps import apps
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.models import Patient
from booking.models import Appointment, AppointmentItem
from booking.tracking import record_tracking_event
from booking.validators import (
    assert_not_duplicate,
    load_selected_items,
    lock_available_slot,
    normalized_address,
    sqlite_slot_guard,
)
from core.choices import AppointmentStatus, PaymentStatus, Role
from core.exceptions import InvalidTransition

logger = logging.getLogger(__name__)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    AppointmentStatus.BOOKED: {AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED},
    AppointmentStatus.CONFIRMED: {AppointmentStatus.SAMPLE_COLLECTED, AppointmentStatus.CANCELLED},
    AppointmentStatus.SAMPLE_COLLECTED: {AppointmentStatus.PROCESSING},
    AppointmentStatus.PROCESSING: {AppointmentStatus.REPORT_READY},
    AppointmentStatus.REPORT_READY: {AppointmentStatus.COMPLETED},
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.CANCELLED: set(),
}

STATUS_EVENT_TITLES: dict[str, str] = {
    AppointmentStatus.CONFIRMED: "Appointment confirmed",
    AppointmentStatus.SAMPLE_COLLECTED: "Sample collected",
    AppointmentStatus.PROCESSING: "Sample processing started",
    AppointmentStatus.REPORT_READY: "Diagnostic report ready",
    AppointmentStatus.COMPLETED: "Appointment completed",
    AppointmentStatus.CANCELLED: "Appointment cancelled",
}


@dataclass(frozen=True)
class BookingPayload:
    """Input arguments required to place a new appointment booking."""

    patient: Patient
    slot_id: int
    collection_type: str
    address: str
    test_ids: list[int]
    package_ids: list[int]
    notes: str = ""


def _emit_post_commit(signal_name: str, appointment_id: int) -> None:
    """Schedule domain signal emission after the current transaction commits."""
    if not apps.is_installed("notifications"):
        return
    from notifications import signals as notif_signals

    signal_map = {
        "booked": notif_signals.appointment_booked,
        "rescheduled": notif_signals.appointment_rescheduled,
        "status_changed": notif_signals.appointment_status_changed,
    }
    target = signal_map[signal_name]
    transaction.on_commit(lambda: target.send(sender=Appointment, appointment_id=appointment_id))


def book_appointment(payload: BookingPayload) -> Appointment:
    """Create an Appointment, snapshotted items, and initial tracking event atomically."""
    cleaned_address = normalized_address(payload.collection_type, payload.address)
    tests, packages = load_selected_items(payload.test_ids, payload.package_ids)
    total = sum((item.price for item in tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in packages), Decimal("0.00")
    )
    with sqlite_slot_guard(payload.slot_id), transaction.atomic():
        slot = lock_available_slot(payload.slot_id)
        assert_not_duplicate(payload.patient, slot, tests, packages)
        appointment = Appointment(
            patient=payload.patient,
            slot=slot,
            collection_type=payload.collection_type,
            address=cleaned_address,
            status=AppointmentStatus.BOOKED,
            total_amount=total,
            notes=payload.notes.strip(),
        )
        appointment.full_clean()
        appointment.save()
        lines = [
            AppointmentItem(appointment=appointment, test=item, unit_price=item.price)
            for item in tests
        ] + [
            AppointmentItem(appointment=appointment, package=pkg, unit_price=pkg.price)
            for pkg in packages
        ]
        AppointmentItem.objects.bulk_create(lines)
        record_tracking_event(
            appointment=appointment,
            stage=AppointmentStatus.BOOKED,
            title="Appointment booked",
            note=f"Sample ID: {appointment.sample_code} ({slot.display_label})",
            actor=payload.patient.user,
        )
        logger.info(
            "Appointment booked appointment_id=%s user_id=%s slot_id=%s",
            appointment.pk,
            payload.patient.user_id,
            slot.pk,
        )
        _emit_post_commit("booked", appointment.pk)
        return appointment


def transition_appointment(
    appointment: Appointment,
    new_status: str,
    actor=None,
    note: str = "",
) -> Appointment:
    """Move appointment to new_status if permitted by ALLOWED_TRANSITIONS."""
    allowed = ALLOWED_TRANSITIONS.get(appointment.status, set())
    if new_status not in allowed:
        raise InvalidTransition(f"This appointment is already {appointment.get_status_display()}.")
    with transaction.atomic():
        appointment.status = new_status
        fields = ["status"]
        if new_status == AppointmentStatus.CONFIRMED:
            appointment.confirmed_at = timezone.now()
            fields.append("confirmed_at")
        elif new_status == AppointmentStatus.CANCELLED:
            appointment.cancelled_at = timezone.now()
            fields.append("cancelled_at")
        appointment.save(update_fields=fields)
        record_tracking_event(
            appointment=appointment,
            stage=new_status,
            title=STATUS_EVENT_TITLES.get(new_status, new_status),
            note=note,
            actor=actor,
        )
        logger.info(
            "Appointment transitioned appointment_id=%s status=%s",
            appointment.pk,
            new_status,
        )
        _emit_post_commit("status_changed", appointment.pk)
        return appointment


def cancel_appointment(appointment: Appointment, actor_user) -> Appointment:
    """Cancel an appointment if owned by actor or managed by staff/admin."""
    is_privileged = actor_user.is_superuser or getattr(actor_user, "role", None) in (
        Role.STAFF,
        Role.ADMIN,
    )
    if not is_privileged and appointment.patient.user_id != actor_user.pk:
        raise PermissionDenied("You may only cancel your own appointments.")
    with transaction.atomic():
        updated = transition_appointment(
            appointment,
            AppointmentStatus.CANCELLED,
            actor=actor_user,
        )
        payment = getattr(updated, "payment", None)
        if payment is not None and payment.status == PaymentStatus.PAID:
            payment.status = PaymentStatus.REFUNDED
            payment.save(update_fields=["status"])
            logger.info("Payment refunded on cancel appointment_id=%s", updated.pk)
        return updated


def reschedule_appointment(
    appointment: Appointment,
    new_slot_id: int,
    actor=None,
) -> Appointment:
    """Move an active BOOKED or CONFIRMED appointment to a new open slot."""
    if appointment.status not in (AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED):
        raise InvalidTransition("Only booked or confirmed appointments can be rescheduled.")
    with sqlite_slot_guard(new_slot_id), transaction.atomic():
        new_slot = lock_available_slot(new_slot_id)
        appointment.slot = new_slot
        appointment.save(update_fields=["slot"])
        record_tracking_event(
            appointment=appointment,
            stage="RESCHEDULED",
            title="Appointment rescheduled",
            note=f"Moved to {new_slot.display_label}",
            actor=actor,
        )
        logger.info(
            "Appointment rescheduled appointment_id=%s new_slot_id=%s",
            appointment.pk,
            new_slot.pk,
        )
        _emit_post_commit("rescheduled", appointment.pk)
        return appointment


def confirm_appointment(appointment: Appointment, actor=None) -> Appointment:
    """Move a booked appointment into CONFIRMED status."""
    return transition_appointment(appointment, AppointmentStatus.CONFIRMED, actor=actor)


def collect_sample(appointment: Appointment, actor=None) -> Appointment:
    """Mark a confirmed appointment sample as collected."""
    return transition_appointment(appointment, AppointmentStatus.SAMPLE_COLLECTED, actor=actor)


def start_processing(appointment: Appointment, actor=None) -> Appointment:
    """Move a collected sample into lab PROCESSING status."""
    return transition_appointment(appointment, AppointmentStatus.PROCESSING, actor=actor)


def mark_report_ready(appointment: Appointment, actor=None) -> Appointment:
    """Move a processing appointment into REPORT_READY status."""
    return transition_appointment(appointment, AppointmentStatus.REPORT_READY, actor=actor)


def complete_appointment(appointment: Appointment, actor=None) -> Appointment:
    """Mark a report-ready appointment as COMPLETED."""
    return transition_appointment(appointment, AppointmentStatus.COMPLETED, actor=actor)
