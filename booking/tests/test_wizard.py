"""Tests covering T-3.3 Booking wizard steps, idempotency, ownership, and DB constraints."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from booking.models import Appointment, AppointmentItem
from booking.services import BookingPayload, book_appointment, reschedule_appointment
from core.choices import AppointmentStatus, CollectionType
from core.exceptions import DuplicateBooking, InvalidTransition
from tests.factories import AppointmentFactory, PatientFactory, TestPackageFactory


@pytest.mark.django_db
def test_wizard_flow_and_double_post_idempotency(patient_client, patient, future_slot, sample_test):
    """T-3.3.9: Wizard persists cart across steps and double POST creates 1 appointment."""
    step1_url = reverse("booking:step1")
    step2_url = reverse("booking:step2")
    step3_url = reverse("booking:step3")

    assert patient_client.get(step1_url).status_code == 200
    assert (
        patient_client.post(
            step1_url, {"test_ids": [sample_test.pk], "package_ids": []}
        ).status_code
        == 302
    )
    assert patient_client.get(step2_url).status_code == 200
    assert (
        patient_client.post(
            step2_url,
            {
                "slot": future_slot.pk,
                "collection_type": CollectionType.HOME_COLLECTION,
                "address": "12 Hill Road",
                "notes": "Morning preferred",
            },
        ).status_code
        == 302
    )
    assert patient_client.get(step3_url).status_code == 200

    first_submit = patient_client.post(step3_url)
    assert first_submit.status_code == 302
    assert Appointment.objects.filter(patient=patient).count() == 1

    second_submit = patient_client.post(step3_url)
    assert second_submit.status_code in (302, 400)
    assert Appointment.objects.filter(patient=patient).count() == 1

    with pytest.raises(DuplicateBooking):
        book_appointment(
            BookingPayload(
                patient=patient,
                slot_id=future_slot.pk,
                collection_type=CollectionType.HOME_COLLECTION,
                address="12 Hill Road",
                test_ids=[sample_test.pk],
                package_ids=[],
            )
        )


@pytest.mark.django_db
def test_booking_detail_ownership_cart_add_and_item_constraint(
    patient_client, patient, staff_client, future_slot, sample_test
):
    """Verify detail ownership check, quick-add cart route, and AppointmentItem XOR constraint."""
    pkg = TestPackageFactory()
    assert (
        patient_client.post(reverse("booking:cart_add"), {"test_id": sample_test.pk}).status_code
        == 302
    )
    assert (
        patient_client.post(reverse("booking:cart_add"), {"package_id": pkg.pk}).status_code == 302
    )

    appt = AppointmentFactory(patient=patient, slot=future_slot)
    other = PatientFactory()
    other_appt = AppointmentFactory(patient=other, slot=future_slot)

    assert patient_client.get(reverse("booking:detail", kwargs={"pk": appt.pk})).status_code == 200
    assert (
        patient_client.get(reverse("booking:detail", kwargs={"pk": other_appt.pk})).status_code
        == 403
    )
    assert staff_client.get(reverse("booking:detail", kwargs={"pk": appt.pk})).status_code == 200

    bad_empty = AppointmentItem(appointment=appt, unit_price=Decimal("10.00"))
    with pytest.raises(ValidationError):
        bad_empty.clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_empty.save()

    bad_both = AppointmentItem(
        appointment=appt, test=sample_test, package=pkg, unit_price=Decimal("10.00")
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        bad_both.save()


@pytest.mark.django_db
def test_wizard_guards_form_errors_and_owner_cancel_post(
    patient_client, patient, future_slot, sample_test
):
    """Verify wizard redirects on empty cart, form validation errors, and POST cancel."""
    assert patient_client.get(reverse("booking:step2")).status_code == 302
    assert patient_client.get(reverse("booking:step3")).status_code == 302

    empty_step1 = patient_client.post(reverse("booking:step1"), {"test_ids": [], "package_ids": []})
    assert empty_step1.status_code == 200
    assert empty_step1.context["form"].errors

    patient_client.post(reverse("booking:step1"), {"test_ids": [sample_test.pk]})
    assert patient_client.get(reverse("booking:step3")).status_code == 302
    bad_step2 = patient_client.post(
        reverse("booking:step2"),
        {"slot": future_slot.pk, "collection_type": CollectionType.HOME_COLLECTION, "address": ""},
    )
    assert bad_step2.status_code == 200
    assert "address" in bad_step2.context["form"].errors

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
    cancel_url = reverse("booking:cancel", kwargs={"pk": appt.pk})
    assert patient_client.post(cancel_url).status_code == 302
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.CANCELLED
    assert patient_client.post(cancel_url).status_code == 302

    with pytest.raises(InvalidTransition):
        reschedule_appointment(appt, future_slot.pk)


@pytest.mark.django_db
def test_step1_cart_summary_and_step2_full_slot_disabled(
    patient_client, patient, future_slot, sample_test
):
    """4.1, 4.2, 4.3: Step 1 shows cart empty/running total; Step 2 marks full slots disabled."""
    step1_resp = patient_client.get(reverse("booking:step1"))
    assert b"Your cart is empty." in step1_resp.content

    pkg = TestPackageFactory(price=Decimal("1000.00"))
    patient_client.post(reverse("booking:cart_add"), {"test_id": sample_test.pk})
    patient_client.post(reverse("booking:cart_add"), {"package_id": pkg.pk})
    step1_populated = patient_client.get(reverse("booking:step1"))
    assert step1_populated.context["cart_count"] == 2
    assert step1_populated.context["cart_total"] == "1,350.00 INR"

    from datetime import date, time, timedelta

    from tests.factories import TimeSlotFactory

    full_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=3),
        start_time=time(16, 0),
        end_time=time(16, 30),
        max_bookings=1,
    )
    AppointmentFactory(slot=full_slot)
    step2_resp = patient_client.get(reverse("booking:step2"))
    assert step2_resp.status_code == 200
    assert b"Full" in step2_resp.content
    assert b"disabled" in step2_resp.content

    rejected = patient_client.post(
        reverse("booking:step2"),
        {"slot": full_slot.pk, "collection_type": CollectionType.LAB_VISIT},
    )
    assert rejected.status_code == 200
    assert "slot" in rejected.context["form"].errors
