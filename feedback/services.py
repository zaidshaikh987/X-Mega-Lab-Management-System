"""Write operations for submitting patient feedback with ownership guards."""

import logging

from django.core.exceptions import PermissionDenied
from django.db import transaction

from booking.models import Appointment
from core.choices import AppointmentStatus
from core.exceptions import AppError
from feedback.models import Feedback

logger = logging.getLogger(__name__)


def submit_feedback(
    appointment: Appointment,
    actor_user,
    rating: int,
    comments: str,
) -> Feedback:
    """Create a single Feedback entry for an eligible patient appointment."""
    if appointment.patient.user_id != actor_user.pk:
        raise PermissionDenied("You may only submit feedback for your own appointment.")
    if appointment.status not in (AppointmentStatus.REPORT_READY, AppointmentStatus.COMPLETED):
        raise AppError("Feedback is available once your report is ready.")
    if Feedback.objects.filter(appointment=appointment).exists():
        raise AppError("Feedback has already been submitted for this appointment.")
    with transaction.atomic():
        created = Feedback.objects.create(
            appointment=appointment,
            rating=rating,
            comments=comments.strip(),
        )
        logger.info(
            "Feedback submitted appointment_id=%s user_id=%s rating=%s",
            appointment.pk,
            actor_user.pk,
            rating,
        )
        return created
