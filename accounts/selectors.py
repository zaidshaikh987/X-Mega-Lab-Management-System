"""Read queries for accounts and patient appointment history."""

from django.apps import apps
from django.db.models import QuerySet

from accounts.models import LabStaff, Patient, User


def get_patient_queryset() -> QuerySet[Patient]:
    """Return base Patient queryset with linked user preloaded."""
    return Patient.objects.select_related("user")


def get_staff_queryset() -> QuerySet[LabStaff]:
    """Return base LabStaff queryset with linked user preloaded."""
    return LabStaff.objects.select_related("user")


def get_patient_for_user(user: User) -> Patient | None:
    """Return the Patient profile for a user, or None if missing."""
    return get_patient_queryset().filter(user=user).first()


def list_patient_appointments(patient: Patient):
    """Return the patient's appointments ordered newest first."""
    if not apps.is_installed("booking"):
        return []
    appointment_model = apps.get_model("booking", "Appointment")
    related_names = [
        field.name
        for field in appointment_model._meta.get_fields()
        if field.name in ("slot", "payment", "report")
    ]
    return (
        appointment_model.objects.filter(patient=patient)
        .select_related(*related_names)
        .prefetch_related("items__test", "items__package")
        .order_by("-booked_at")
    )
