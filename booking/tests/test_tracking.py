"""Tests for QR sample tracking, lifecycle events, and home collection dispatch."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import PermissionDenied
from django.urls import reverse
from django.utils import timezone
from freezegun import freeze_time

from booking.forms import RescheduleSlotForm
from booking.models import SampleTrackingEvent
from booking.selectors import (
    find_appointment_by_code,
    get_appointment_by_token_for_actor,
    list_active_lab_staff,
)
from booking.services import BookingPayload, book_appointment, cancel_appointment
from booking.tracking import (
    HomeAssignmentPayload,
    assign_home_collection,
    build_lifecycle_steps,
)
from core.choices import AppointmentStatus, CollectionType
from core.exceptions import InvalidTransition
from core.utils import render_qr_png, render_qr_svg
from tests.factories import AppointmentFactory, PatientFactory, TimeSlotFactory


@pytest.mark.django_db
def test_qr_rendering_and_tracking_lookup(
    client, patient_client, staff_client, patient, future_slot, sample_test
):
    """Verify QR SVG/PNG generation, unique sample_code, and token/code lookup permissions."""
    appt = book_appointment(
        BookingPayload(
            patient=patient,
            slot_id=future_slot.pk,
            collection_type=CollectionType.LAB_VISIT,
            address="",
            test_ids=[sample_test.pk],
            package_ids=[],
        )
    )
    assert appt.sample_code.startswith("CLB-")
    assert SampleTrackingEvent.objects.filter(appointment=appt, stage="BOOKED").exists()

    svg = render_qr_svg(f"/booking/track/{appt.tracking_token}/")
    png = render_qr_png(f"/booking/track/{appt.tracking_token}/")
    assert "<svg" in svg
    assert png.startswith(b"\x89PNG")

    assert find_appointment_by_code(appt.sample_code).pk == appt.pk
    assert find_appointment_by_code(str(appt.tracking_token)).pk == appt.pk
    assert (
        find_appointment_by_code(f"https://citylab.test/booking/track/{appt.tracking_token}/").pk
        == appt.pk
    )
    assert find_appointment_by_code("CLB-INVALID") is None
    assert find_appointment_by_code("") is None
    assert list_active_lab_staff().count() == 1

    track_url = reverse("booking:track", kwargs={"token": appt.tracking_token})
    assert client.get(track_url).status_code == 302
    assert patient_client.get(track_url).status_code == 200
    assert staff_client.get(track_url).status_code == 200

    other = PatientFactory()
    with pytest.raises(PermissionDenied):
        get_appointment_by_token_for_actor(appt.tracking_token, other.user)

    scan_url = reverse("staff:scan")
    bad_scan = staff_client.post(scan_url, {"code": "UNKNOWN-CODE"})
    assert bad_scan.status_code == 200
    assert "code" in bad_scan.context["form"].errors

    good_scan = staff_client.post(scan_url, {"code": appt.sample_code})
    assert good_scan.status_code == 302
    assert good_scan["Location"] == track_url


@pytest.mark.django_db
def test_home_collection_dispatch_lifecycle_and_cancelled_steps(
    patient_client, staff_client, patient, staff, future_slot, sample_test
):
    """Verify home staff assignment, ETA timeline steps, and invalid dispatch guards."""
    lab_appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        collection_type=CollectionType.LAB_VISIT,
    )
    with pytest.raises(InvalidTransition):
        assign_home_collection(
            HomeAssignmentPayload(appointment=lab_appt, staff=staff, estimated_arrival=None)
        )

    home_appt = book_appointment(
        BookingPayload(
            patient=patient,
            slot_id=future_slot.pk,
            collection_type=CollectionType.HOME_COLLECTION,
            address="12 Hill Road",
            test_ids=[sample_test.pk],
            package_ids=[],
        )
    )
    eta_dt = timezone.now() + timedelta(days=1)
    assign_url = reverse("staff:assign_home_collection", kwargs={"pk": home_appt.pk})
    assert patient_client.get(assign_url).status_code == 403
    assert staff_client.get(assign_url).status_code == 200

    resp = staff_client.post(
        assign_url,
        {
            "assigned_staff": staff.pk,
            "estimated_arrival": timezone.localtime(eta_dt).strftime("%Y-%m-%dT%H:%M"),
            "note": "Phlebotomist departing shortly.",
        },
    )
    assert resp.status_code == 302
    home_appt.refresh_from_db()
    assert home_appt.assigned_staff_id == staff.pk
    assert home_appt.estimated_arrival is not None
    assert home_appt.events.filter(stage="HOME_DISPATCH").exists()

    steps = build_lifecycle_steps(home_appt)
    assert steps[0].code == AppointmentStatus.BOOKED
    assert steps[0].is_current

    detail_resp = patient_client.get(reverse("booking:detail", kwargs={"pk": home_appt.pk}))
    assert detail_resp.status_code == 200
    assert b"Phlebotomist" in detail_resp.content

    cancel_appointment(home_appt, patient.user)
    cancelled_steps = build_lifecycle_steps(home_appt)
    assert all(not s.is_current for s in cancelled_steps)
    with pytest.raises(InvalidTransition):
        assign_home_collection(
            HomeAssignmentPayload(appointment=home_appt, staff=staff, estimated_arrival=None)
        )


@pytest.mark.django_db
def test_reschedule_form_excludes_already_passed_today_slots():
    """Reschedule form excludes today's slots whose start_time has already passed."""
    with freeze_time(datetime(2026, 12, 15, 13, 0, tzinfo=ZoneInfo("Asia/Kolkata"))):
        passed = TimeSlotFactory(
            slot_date=date(2026, 12, 15),
            start_time=time(9, 0),
            end_time=time(9, 30),
        )
        upcoming = TimeSlotFactory(
            slot_date=date(2026, 12, 15),
            start_time=time(16, 0),
            end_time=time(16, 30),
        )
        form = RescheduleSlotForm()
        qs_ids = list(form.fields["slot"].queryset.values_list("pk", flat=True))
        assert passed.pk not in qs_ids
        assert upcoming.pk in qs_ids
