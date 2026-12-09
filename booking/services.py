"""Write operations enforcing booking invariants, row locks, and status transitions."""

import logging
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db import connection, transaction
from django.utils import timezone

from accounts.models import Patient
from booking.models import Appointment, AppointmentItem
from catalog.models import Test, TestPackage
from core.choices import AppointmentStatus, CollectionType, PaymentStatus, Role
from core.exceptions import AppError, DuplicateBooking, InvalidTransition, SlotUnavailable
from scheduling.models import TimeSlot

logger = logging.getLogger(__name__)

_SQLITE_LOCK_MAP_GUARD = threading.Lock()
_SQLITE_SLOT_LOCKS: dict[int, threading.Lock] = {}

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    AppointmentStatus.BOOKED: {AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED},
    AppointmentStatus.CONFIRMED: {AppointmentStatus.SAMPLE_COLLECTED, AppointmentStatus.CANCELLED},
    AppointmentStatus.SAMPLE_COLLECTED: {AppointmentStatus.PROCESSING},
    AppointmentStatus.PROCESSING: {AppointmentStatus.REPORT_READY},
    AppointmentStatus.REPORT_READY: {AppointmentStatus.COMPLETED},
    AppointmentStatus.COMPLETED: set(),
    AppointmentStatus.CANCELLED: set(),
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


@contextmanager
def _sqlite_slot_guard(slot_id: int):
    """Serialize slot transactions in-process only on SQLite where FOR UPDATE is a no-op."""
    if connection.vendor != "sqlite":
        yield
        return
    with _SQLITE_LOCK_MAP_GUARD:
        slot_lock = _SQLITE_SLOT_LOCKS.setdefault(slot_id, threading.Lock())
    with slot_lock:
        yield


def _lock_available_slot(slot_id: int) -> TimeSlot:
    """Lock slot row and assert it is active, non-past, and below capacity."""
    try:
        slot = TimeSlot.objects.select_for_update().get(pk=slot_id, is_active=True)
    except TimeSlot.DoesNotExist as exc:
        raise SlotUnavailable("Selected time slot is unavailable.") from exc
    if slot.slot_date < date.today():
        raise SlotUnavailable("Appointments cannot be booked for a past date.")
    active_count = slot.appointments.exclude(status=AppointmentStatus.CANCELLED).count()
    if active_count >= slot.max_bookings:
        raise SlotUnavailable("That time slot just filled up. Pick another.")
    return slot


def _load_selected_items(
    test_ids: list[int], package_ids: list[int]
) -> tuple[list[Test], list[TestPackage]]:
    """Fetch active Tests and TestPackages or raise AppError if empty."""
    tests = list(Test.objects.filter(pk__in=test_ids, is_active=True))
    packages = list(TestPackage.objects.filter(pk__in=package_ids, is_active=True))
    if not tests and not packages:
        raise AppError("Select at least one test or package before booking.")
    return tests, packages


def _assert_not_duplicate(
    patient: Patient, slot: TimeSlot, tests: list[Test], packages: list[TestPackage]
) -> None:
    """Reject identical active bookings for the same patient, slot, and item set."""
    cutoff = timezone.now() - timedelta(seconds=60)
    target_signature = (
        sorted(item.pk for item in tests),
        sorted(pkg.pk for pkg in packages),
    )
    recent = (
        Appointment.objects.filter(patient=patient, slot=slot, booked_at__gte=cutoff)
        .exclude(status=AppointmentStatus.CANCELLED)
        .prefetch_related("items")
    )
    for existing in recent:
        existing_sig = (
            sorted(line.test_id for line in existing.items.all() if line.test_id),
            sorted(line.package_id for line in existing.items.all() if line.package_id),
        )
        if existing_sig == target_signature:
            raise DuplicateBooking("You already have this booking.")


def _normalized_address(collection_type: str, address: str) -> str:
    """Validate address for HOME_COLLECTION and clear it for LAB_VISIT."""
    if collection_type == CollectionType.HOME_COLLECTION:
        cleaned = address.strip()
        if not cleaned:
            raise AppError("Please enter a home address for home sample collection.")
        return cleaned
    return ""


def book_appointment(payload: BookingPayload) -> Appointment:
    """Create an Appointment and snapshotted AppointmentItems atomically."""
    cleaned_address = _normalized_address(payload.collection_type, payload.address)
    tests, packages = _load_selected_items(payload.test_ids, payload.package_ids)
    total = sum((item.price for item in tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in packages), Decimal("0.00")
    )
    with _sqlite_slot_guard(payload.slot_id), transaction.atomic():
        slot = _lock_available_slot(payload.slot_id)
        _assert_not_duplicate(payload.patient, slot, tests, packages)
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
        logger.info(
            "Appointment booked appointment_id=%s user_id=%s slot_id=%s",
            appointment.pk,
            payload.patient.user_id,
            slot.pk,
        )
        return appointment


def transition_appointment(appointment: Appointment, new_status: str) -> Appointment:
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
        logger.info(
            "Appointment transitioned appointment_id=%s status=%s",
            appointment.pk,
            new_status,
        )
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
        updated = transition_appointment(appointment, AppointmentStatus.CANCELLED)
        payment = getattr(updated, "payment", None)
        if payment is not None and payment.status == PaymentStatus.PAID:
            payment.status = PaymentStatus.REFUNDED
            payment.save(update_fields=["status"])
            logger.info("Payment refunded on cancel appointment_id=%s", updated.pk)
        return updated


def reschedule_appointment(appointment: Appointment, new_slot_id: int) -> Appointment:
    """Move an active BOOKED or CONFIRMED appointment to a new open slot."""
    if appointment.status not in (AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED):
        raise InvalidTransition("Only booked or confirmed appointments can be rescheduled.")
    with _sqlite_slot_guard(new_slot_id), transaction.atomic():
        new_slot = _lock_available_slot(new_slot_id)
        appointment.slot = new_slot
        appointment.save(update_fields=["slot"])
        logger.info(
            "Appointment rescheduled appointment_id=%s new_slot_id=%s",
            appointment.pk,
            new_slot.pk,
        )
        return appointment


def confirm_appointment(appointment: Appointment) -> Appointment:
    """Move a booked appointment into CONFIRMED status."""
    return transition_appointment(appointment, AppointmentStatus.CONFIRMED)


def collect_sample(appointment: Appointment) -> Appointment:
    """Mark a confirmed appointment sample as collected."""
    return transition_appointment(appointment, AppointmentStatus.SAMPLE_COLLECTED)


def start_processing(appointment: Appointment) -> Appointment:
    """Move a collected sample into lab PROCESSING status."""
    return transition_appointment(appointment, AppointmentStatus.PROCESSING)


def mark_report_ready(appointment: Appointment) -> Appointment:
    """Move a processing appointment into REPORT_READY status."""
    return transition_appointment(appointment, AppointmentStatus.REPORT_READY)


def complete_appointment(appointment: Appointment) -> Appointment:
    """Mark a report-ready appointment as COMPLETED."""
    return transition_appointment(appointment, AppointmentStatus.COMPLETED)
