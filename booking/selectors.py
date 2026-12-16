"""Read queries for appointments, tracking lookups, and wizard summaries."""

import uuid
from datetime import date
from decimal import Decimal

from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404

from accounts.models import LabStaff, Patient
from booking.models import Appointment
from catalog.models import Test, TestPackage
from core.choices import Role


def get_appointment_queryset() -> QuerySet[Appointment]:
    """Return Appointment queryset preloading related patient, slot, staff, items, and payment."""
    return Appointment.objects.select_related(
        "patient__user",
        "slot",
        "assigned_staff__user",
        "payment",
        "report",
        "feedback",
    ).prefetch_related(
        "items__test",
        "items__package",
        "events__actor",
        "report__parameters",
    )


def get_appointment_by_pk_or_404(pk: int) -> Appointment:
    """Fetch any appointment by primary key or raise 404."""
    return get_object_or_404(get_appointment_queryset(), pk=pk)


def _check_actor_access(appointment: Appointment, user) -> Appointment:
    """Enforce patient ownership or staff/admin privileges on an appointment."""
    if user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN):
        return appointment
    if appointment.patient.user_id != user.pk:
        raise PermissionDenied("You may only view your own appointments.")
    return appointment


def get_appointment_for_actor(pk: int, user) -> Appointment:
    """Fetch an appointment by pk enforcing patient ownership or staff/admin privileges."""
    return _check_actor_access(get_appointment_by_pk_or_404(pk), user)


def get_appointment_by_token_for_actor(token, user) -> Appointment:
    """Fetch an appointment by tracking_token enforcing ownership or staff privileges."""
    appointment = get_object_or_404(get_appointment_queryset(), tracking_token=token)
    return _check_actor_access(appointment, user)


def find_appointment_by_code(raw_code: str) -> Appointment | None:
    """Find an appointment by sample_code or tracking_token string."""
    cleaned = raw_code.strip()
    if not cleaned:
        return None
    if "/booking/track/" in cleaned:
        cleaned = cleaned.rstrip("/").rsplit("/", maxsplit=1)[-1]
    qs = get_appointment_queryset()
    by_code = qs.filter(sample_code__iexact=cleaned).first()
    if by_code is not None:
        return by_code
    try:
        parsed_uuid = uuid.UUID(cleaned)
    except ValueError:
        return None
    return qs.filter(tracking_token=parsed_uuid).first()


def list_appointments_for_patient(patient: Patient) -> QuerySet[Appointment]:
    """Return patient's appointments ordered newest first."""
    return get_appointment_queryset().filter(patient=patient).order_by("-booked_at")


def list_staff_appointments(
    slot_date: date | None = None,
    status: str = "",
) -> QuerySet[Appointment]:
    """Return appointments for the staff queue ordered newest first."""
    qs = get_appointment_queryset().order_by("-booked_at", "-id")
    if slot_date is not None:
        qs = qs.filter(slot__slot_date=slot_date)
    if status:
        qs = qs.filter(status=status)
    return qs


def list_active_lab_staff() -> QuerySet[LabStaff]:
    """Return active laboratory staff profiles for dispatch assignment."""
    return (
        LabStaff.objects.select_related("user")
        .filter(user__is_active=True)
        .order_by("designation", "user__email")
    )


def resolve_cart_catalog_summary(
    test_ids: list[int], package_ids: list[int]
) -> tuple[list[Test], list[TestPackage], Decimal]:
    """Load selected active tests and packages alongside their combined price."""
    tests = list(Test.objects.filter(pk__in=test_ids, is_active=True).order_by("name"))
    packages = list(
        TestPackage.objects.filter(pk__in=package_ids, is_active=True)
        .prefetch_related("tests")
        .order_by("name")
    )
    total = sum((item.price for item in tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in packages), Decimal("0.00")
    )
    return tests, packages, total
