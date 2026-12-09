"""Booking invariant checks and concurrency guards."""

import threading
from contextlib import contextmanager
from datetime import timedelta

from django.db import connection
from django.utils import timezone

from accounts.models import Patient
from booking.models import Appointment
from catalog.models import Test, TestPackage
from core.choices import AppointmentStatus, CollectionType
from core.exceptions import AppError, DuplicateBooking, SlotUnavailable
from scheduling.models import TimeSlot

_SQLITE_LOCK_MAP_GUARD = threading.Lock()
_SQLITE_SLOT_LOCKS: dict[int, threading.Lock] = {}


@contextmanager
def sqlite_slot_guard(slot_id: int):
    """Serialize slot transactions in-process on SQLite where FOR UPDATE is a no-op."""
    if connection.vendor != "sqlite":
        yield
        return
    with _SQLITE_LOCK_MAP_GUARD:
        slot_lock = _SQLITE_SLOT_LOCKS.setdefault(slot_id, threading.Lock())
    with slot_lock:
        yield


def lock_available_slot(slot_id: int) -> TimeSlot:
    """Lock slot row and assert it is active, non-past, and below capacity."""
    try:
        slot = TimeSlot.objects.select_for_update().get(pk=slot_id, is_active=True)
    except TimeSlot.DoesNotExist as exc:
        raise SlotUnavailable("Selected time slot is unavailable.") from exc
    now = timezone.localtime()
    if slot.slot_date < now.date() or (
        slot.slot_date == now.date() and slot.start_time <= now.time()
    ):
        raise SlotUnavailable("Appointments cannot be booked for a past date or time.")
    active_count = slot.appointments.exclude(status=AppointmentStatus.CANCELLED).count()
    if active_count >= slot.max_bookings:
        raise SlotUnavailable("That time slot just filled up. Pick another.")
    return slot


def load_selected_items(
    test_ids: list[int], package_ids: list[int]
) -> tuple[list[Test], list[TestPackage]]:
    """Fetch active Tests and TestPackages or raise AppError if empty."""
    tests = list(Test.objects.filter(pk__in=test_ids, is_active=True))
    packages = list(TestPackage.objects.filter(pk__in=package_ids, is_active=True))
    if not tests and not packages:
        raise AppError("Select at least one test or package before booking.")
    return tests, packages


def assert_not_duplicate(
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


def normalized_address(collection_type: str, address: str) -> str:
    """Validate address for HOME_COLLECTION and clear it for LAB_VISIT."""
    if collection_type == CollectionType.HOME_COLLECTION:
        cleaned = address.strip()
        if not cleaned:
            raise AppError("Please enter a home address for home sample collection.")
        return cleaned
    return ""
