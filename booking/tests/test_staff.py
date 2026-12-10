"""Tests for staff daily queue, rescheduling, and sample workflow transitions."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from core.choices import AppointmentStatus, PaymentMode, PaymentStatus
from core.exceptions import InvalidTransition
from payments.services import PaymentPayload, record_payment
from tests.factories import AppointmentFactory, TimeSlotFactory


@pytest.mark.django_db
def test_staff_queue_permissions_and_date_filter(
    client, patient_client, staff_client, admin_client, patient, future_slot
):
    """Enforce staff/admin access on /staff/ and filter appointments by date."""
    queue_url = reverse("staff:queue")
    assert client.get(queue_url).status_code == 302
    assert patient_client.get(queue_url).status_code == 403
    assert staff_client.get(queue_url).status_code == 200
    assert admin_client.get(queue_url).status_code == 200

    appt = AppointmentFactory(patient=patient, slot=future_slot)
    other_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=5),
        start_time=time(11, 0),
        end_time=time(11, 30),
    )
    later_appt = AppointmentFactory(patient=patient, slot=other_slot)

    resp = staff_client.get(queue_url, {"date": future_slot.slot_date.isoformat()})
    assert resp.status_code == 200
    listed = list(resp.context["appointments"])
    assert appt in listed
    assert later_appt not in listed


@pytest.mark.django_db
def test_staff_status_transitions_legal_and_illegal(
    staff_client, patient_client, patient, future_slot
):
    """Exercise legal staff transitions and block skipping workflow stages."""
    from booking.services import (
        collect_sample,
        complete_appointment,
        confirm_appointment,
        mark_report_ready,
        start_processing,
    )

    appt = AppointmentFactory(patient=patient, slot=future_slot)
    confirm_url = reverse("staff:confirm", kwargs={"pk": appt.pk})
    collect_url = reverse("staff:collect_sample", kwargs={"pk": appt.pk})
    process_url = reverse("staff:start_processing", kwargs={"pk": appt.pk})
    complete_url = reverse("staff:complete", kwargs={"pk": appt.pk})

    # Patient forbidden on all staff POST routes
    assert patient_client.post(confirm_url).status_code == 403

    # Illegal jump BOOKED -> PROCESSING fails cleanly without mutating status
    assert staff_client.post(process_url).status_code == 302
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.BOOKED

    # Legal chain up to PROCESSING
    assert staff_client.post(confirm_url).status_code == 302
    assert staff_client.post(collect_url).status_code == 302
    assert staff_client.post(process_url).status_code == 302
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.PROCESSING
    assert appt.confirmed_at is not None

    # Complete blocked before REPORT_READY
    with pytest.raises(InvalidTransition):
        complete_appointment(appt)

    mark_report_ready(appt)
    assert staff_client.post(complete_url).status_code == 302
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.COMPLETED

    # Verify helper functions raise InvalidTransition on completed appointment
    for fn in (confirm_appointment, collect_sample, start_processing):
        with pytest.raises(InvalidTransition):
            fn(appt)


@pytest.mark.django_db
def test_staff_reschedule_and_pay_at_lab_settlement(staff_client, patient, future_slot):
    """T-3.3.11 via staff view: reschedule checks capacity and settles pay-at-lab."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("450.00"))
    record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("450.00"),
            mode=PaymentMode.PAY_AT_LAB,
            idempotency_key="staff-settle-1",
        )
    )
    settle_url = reverse("staff:settle_payment", kwargs={"pk": appt.pk})
    assert staff_client.post(settle_url).status_code == 302
    appt.payment.refresh_from_db()
    assert appt.payment.status == PaymentStatus.PAID

    open_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=4),
        start_time=time(12, 0),
        end_time=time(12, 30),
        max_bookings=2,
    )
    full_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=6),
        start_time=time(16, 0),
        end_time=time(16, 30),
        max_bookings=1,
    )
    AppointmentFactory(slot=full_slot)

    resched_url = reverse("staff:reschedule", kwargs={"pk": appt.pk})
    assert staff_client.get(resched_url).status_code == 200

    # Reschedule to open slot works
    assert staff_client.post(resched_url, {"slot": open_slot.pk}).status_code == 302
    appt.refresh_from_db()
    assert appt.slot_id == open_slot.pk

    # Reschedule to full slot keeps old slot and renders error cleanly
    assert staff_client.post(resched_url, {"slot": full_slot.pk}).status_code == 200
    appt.refresh_from_db()
    assert appt.slot_id == open_slot.pk


@pytest.mark.django_db
def test_staff_queue_defaults_to_today_newest_first(staff_client, patient, future_slot):
    """5.1: GET /staff/ defaults to today's appointments ordered newest first."""
    from django.utils import timezone

    today_slot = TimeSlotFactory(
        slot_date=timezone.localdate(),
        start_time=time(10, 0),
        end_time=time(10, 30),
    )
    first_today = AppointmentFactory(patient=patient, slot=today_slot)
    second_today = AppointmentFactory(patient=patient, slot=today_slot)
    future_appt = AppointmentFactory(patient=patient, slot=future_slot)

    default_resp = staff_client.get(reverse("staff:queue"))
    assert default_resp.status_code == 200
    listed = list(default_resp.context["appointments"])
    assert listed == [second_today, first_today]
    assert future_appt not in listed

    all_resp = staff_client.get(reverse("staff:queue"), {"all": "1"})
    assert future_appt in list(all_resp.context["appointments"])

    # Preserves ?all=1 queue filter on transition POST via safe HTTP_REFERER
    confirm_future = staff_client.post(
        reverse("staff:confirm", kwargs={"pk": future_appt.pk}),
        HTTP_REFERER="http://testserver/staff/?all=1",
    )
    assert confirm_future.status_code == 302
    assert confirm_future["Location"] == "http://testserver/staff/?all=1"

    empty_resp = staff_client.get(reverse("staff:queue"), {"date": "2099-01-01"})
    assert empty_resp.status_code == 200
    assert b'href="/staff/?all=1"' in empty_resp.content
