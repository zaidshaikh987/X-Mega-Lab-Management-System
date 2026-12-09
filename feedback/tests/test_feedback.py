"""Tests for patient feedback submission, ownership, and status guards."""

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse

from core.choices import AppointmentStatus
from core.exceptions import AppError
from feedback.models import Feedback
from feedback.services import submit_feedback
from tests.factories import AppointmentFactory, PatientFactory


@pytest.mark.django_db
def test_feedback_submission_ownership_and_status_rules(
    patient_client, staff_client, patient, future_slot
):
    """Allow patient feedback after REPORT_READY and reject duplicates or non-owners."""
    early_appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.BOOKED
    )
    with pytest.raises(AppError):
        submit_feedback(early_appt, patient.user, 5, "Too early")

    ready_appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.REPORT_READY
    )
    other_patient = PatientFactory()
    with pytest.raises(PermissionDenied):
        submit_feedback(ready_appt, other_patient.user, 4, "Not mine")

    url = reverse("feedback:create", kwargs={"appointment_pk": ready_appt.pk})
    assert staff_client.get(url).status_code == 403
    assert patient_client.get(url).status_code == 200

    resp = patient_client.post(url, {"rating": 5, "comments": "Prompt morning visit."})
    assert resp.status_code == 302
    fb = Feedback.objects.get(appointment=ready_appt)
    assert fb.rating == 5
    assert "5/5" in str(fb)

    # Duplicate feedback rejected cleanly
    dup = patient_client.post(url, {"rating": 4, "comments": "Again"})
    assert dup.status_code == 302
    assert Feedback.objects.filter(appointment=ready_appt).count() == 1
