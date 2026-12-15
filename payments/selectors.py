"""Read queries for patient transaction history and receipts."""

from django.db.models import QuerySet

from accounts.models import Patient
from payments.models import Payment


def list_payments_for_patient(patient: Patient) -> QuerySet[Payment]:
    """Return payment records belonging to patient ordered newest first."""
    return (
        Payment.objects.select_related("appointment__slot")
        .filter(appointment__patient=patient)
        .order_by("-created_at", "-id")
    )
