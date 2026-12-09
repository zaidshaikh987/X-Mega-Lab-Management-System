"""Read queries for appointments, ownership checks, and wizard summaries."""

from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404

from accounts.models import Patient
from booking.models import Appointment
from catalog.models import Test, TestPackage
from core.choices import Role


def get_appointment_queryset() -> QuerySet[Appointment]:
    """Return Appointment queryset preloading related patient, slot, items, and payment."""
    return Appointment.objects.select_related(
        "patient__user", "slot", "payment", "report", "feedback"
    ).prefetch_related(
        "items__test",
        "items__package",
    )


def get_appointment_by_pk_or_404(pk: int) -> Appointment:
    """Fetch any appointment by primary key or raise 404."""
    return get_object_or_404(get_appointment_queryset(), pk=pk)


def get_appointment_for_actor(pk: int, user) -> Appointment:
    """Fetch an appointment enforcing patient ownership or staff/admin privileges."""
    appointment = get_appointment_by_pk_or_404(pk)
    if user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN):
        return appointment
    if appointment.patient.user_id != user.pk:
        raise PermissionDenied("You may only view your own appointments.")
    return appointment


def list_appointments_for_patient(patient: Patient) -> QuerySet[Appointment]:
    """Return patient's appointments ordered newest first."""
    return get_appointment_queryset().filter(patient=patient).order_by("-booked_at")


def list_staff_appointments(
    slot_date: date | None = None,
    status: str = "",
) -> QuerySet[Appointment]:
    """Return appointments for the staff queue ordered chronologically by slot."""
    qs = get_appointment_queryset().order_by("slot__slot_date", "slot__start_time", "id")
    if slot_date is not None:
        qs = qs.filter(slot__slot_date=slot_date)
    if status:
        qs = qs.filter(status=status)
    return qs


def resolve_cart_catalog_summary(
    test_ids: list[int], package_ids: list[int]
) -> tuple[list[Test], list[TestPackage], Decimal]:
    """Load selected active tests and packages alongside their combined price."""
    tests = list(Test.objects.filter(pk__in=test_ids, is_active=True).order_by("name"))
    packages = list(TestPackage.objects.filter(pk__in=package_ids, is_active=True).order_by("name"))
    total = sum((item.price for item in tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in packages), Decimal("0.00")
    )
    return tests, packages, total
