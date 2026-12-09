"""Tests covering T-3.3 Booking + Slots invariants, concurrency, and wizard views."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import close_old_connections
from django.urls import reverse

from booking.models import Appointment, AppointmentItem
from booking.services import (
    BookingPayload,
    book_appointment,
    cancel_appointment,
    reschedule_appointment,
)
from core.choices import AppointmentStatus, CollectionType
from core.exceptions import AppError, DuplicateBooking, InvalidTransition, SlotUnavailable
from tests.factories import (
    AppointmentFactory,
    PatientFactory,
    TestFactory,
    TestPackageFactory,
    TimeSlotFactory,
)


@pytest.mark.django_db
def test_booking_decrements_capacity_and_rejects_full_slot(patient, sample_test):
    """T-3.3.1 & T-3.3.2: Booking reduces remaining capacity and rejects when full."""
    slot = TimeSlotFactory(max_bookings=1)
    assert slot.remaining_capacity == 1

    appt = book_appointment(
        BookingPayload(
            patient=patient,
            slot_id=slot.pk,
            collection_type=CollectionType.LAB_VISIT,
            address="",
            test_ids=[sample_test.pk],
            package_ids=[],
        )
    )
    slot.refresh_from_db()
    assert slot.booked_count == 1
    assert slot.remaining_capacity == 0
    assert slot.is_full
    assert appt.status == AppointmentStatus.BOOKED

    other_patient = PatientFactory()
    with pytest.raises(SlotUnavailable):
        book_appointment(
            BookingPayload(
                patient=other_patient,
                slot_id=slot.pk,
                collection_type=CollectionType.LAB_VISIT,
                address="",
                test_ids=[sample_test.pk],
                package_ids=[],
            )
        )
    assert Appointment.objects.filter(slot=slot).count() == 1


@pytest.mark.race
@pytest.mark.django_db(transaction=True)
def test_concurrent_bookings_last_seat_exactly_one_wins(sample_test):
    """T-3.3.3: Concurrent bookings on the last seat allow exactly one winner."""
    slot = TimeSlotFactory(max_bookings=1)
    first_patient = PatientFactory()
    second_patient = PatientFactory()

    def attempt(target_patient):
        close_old_connections()
        try:
            return book_appointment(
                BookingPayload(
                    patient=target_patient,
                    slot_id=slot.pk,
                    collection_type=CollectionType.LAB_VISIT,
                    address="",
                    test_ids=[sample_test.pk],
                    package_ids=[],
                )
            )
        except SlotUnavailable:
            return None
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, [first_patient, second_patient]))

    winners = [res for res in results if res is not None]
    assert len(winners) == 1
    assert Appointment.objects.filter(slot=slot).count() == 1


@pytest.mark.django_db
def test_past_slot_rejected_and_zero_items_rejected(patient, future_slot, sample_test):
    """T-3.3.4 & T-3.3.8: Reject past slot_date and empty test/package selection."""
    past_slot = TimeSlotFactory(
        slot_date=date.today() - timedelta(days=1),
        start_time=time(8, 0),
        end_time=time(8, 30),
    )
    with pytest.raises(SlotUnavailable):
        book_appointment(
            BookingPayload(
                patient=patient,
                slot_id=past_slot.pk,
                collection_type=CollectionType.LAB_VISIT,
                address="",
                test_ids=[sample_test.pk],
                package_ids=[],
            )
        )

    with pytest.raises(AppError):
        book_appointment(
            BookingPayload(
                patient=patient,
                slot_id=future_slot.pk,
                collection_type=CollectionType.LAB_VISIT,
                address="",
                test_ids=[],
                package_ids=[],
            )
        )


@pytest.mark.django_db
def test_collection_type_address_rules_and_price_snapshot(patient, future_slot):
    """T-3.3.5, T-3.3.6 & T-3.3.7: Address validation/clearing and price snapshot."""
    test_item = TestFactory(price=Decimal("400.00"))
    pkg_item = TestPackageFactory(price=Decimal("1100.00"))

    with pytest.raises(AppError):
        book_appointment(
            BookingPayload(
                patient=patient,
                slot_id=future_slot.pk,
                collection_type=CollectionType.HOME_COLLECTION,
                address="   ",
                test_ids=[test_item.pk],
                package_ids=[],
            )
        )

    lab_appt = book_appointment(
        BookingPayload(
            patient=patient,
            slot_id=future_slot.pk,
            collection_type=CollectionType.LAB_VISIT,
            address="Should be cleared",
            test_ids=[test_item.pk],
            package_ids=[pkg_item.pk],
        )
    )
    assert lab_appt.address == ""
    assert lab_appt.total_amount == Decimal("1500.00")

    # Mutate catalog price afterward; existing snapshot must stay untouched
    test_item.price = Decimal("999.00")
    test_item.save(update_fields=["price"])
    lab_appt.refresh_from_db()
    assert lab_appt.total_amount == Decimal("1500.00")

    home_appt = book_appointment(
        BookingPayload(
            patient=patient,
            slot_id=future_slot.pk,
            collection_type=CollectionType.HOME_COLLECTION,
            address="42 Pine Avenue",
            test_ids=[test_item.pk],
            package_ids=[],
        )
    )
    assert home_appt.address == "42 Pine Avenue"

    # Model clean check on HOME_COLLECTION without address
    bad_model = Appointment(
        patient=patient,
        slot=future_slot,
        collection_type=CollectionType.HOME_COLLECTION,
        address="",
        total_amount=Decimal("100.00"),
    )
    with pytest.raises(ValidationError):
        bad_model.clean()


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

    # Second POST of wizard submit creates no duplicate appointment
    second_submit = patient_client.post(step3_url)
    assert second_submit.status_code in (302, 400)
    assert Appointment.objects.filter(patient=patient).count() == 1

    # Service-level duplicate guard for identical slot + item set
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
def test_cancel_and_reschedule_invariants(patient_client, patient, future_slot, sample_test, staff):
    """T-3.3.10 & T-3.3.11: Cancel permissions/transitions and staff reschedule capacity check."""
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
    other_patient = PatientFactory()
    other_appt = AppointmentFactory(patient=other_patient, slot=future_slot)

    # Patient cannot cancel another patient's appointment
    assert (
        patient_client.post(reverse("booking:cancel", kwargs={"pk": other_appt.pk})).status_code
        == 403
    )
    with pytest.raises(PermissionDenied):
        cancel_appointment(other_appt, patient.user)

    # Cancel after REPORT_READY is blocked
    appt.status = AppointmentStatus.REPORT_READY
    appt.save(update_fields=["status"])
    with pytest.raises(InvalidTransition):
        cancel_appointment(appt, patient.user)

    # Own BOOKED appointment cancels cleanly
    cancel_url = reverse("booking:cancel", kwargs={"pk": other_appt.pk})
    assert cancel_url
    cancelled = cancel_appointment(
        AppointmentFactory(patient=patient, slot=future_slot), patient.user
    )
    assert cancelled.status == AppointmentStatus.CANCELLED

    # Reschedule checks new slot capacity
    full_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=3),
        start_time=time(14, 0),
        end_time=time(14, 30),
        max_bookings=1,
    )
    AppointmentFactory(slot=full_slot)
    open_appt = AppointmentFactory(patient=patient, slot=future_slot)
    with pytest.raises(SlotUnavailable):
        reschedule_appointment(open_appt, full_slot.pk)

    spare_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=4),
        start_time=time(15, 0),
        end_time=time(15, 30),
        max_bookings=2,
    )
    moved = reschedule_appointment(open_appt, spare_slot.pk)
    assert moved.slot_id == spare_slot.pk
    assert isinstance(AppointmentItem.objects.first(), AppointmentItem)


@pytest.mark.django_db
def test_booking_detail_ownership_cart_add_and_item_constraint(
    patient_client, patient, staff_client, future_slot, sample_test
):
    """Verify detail ownership check, quick-add cart route, and AppointmentItem XOR constraint."""
    from django.db import IntegrityError, transaction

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

    # AppointmentItem XOR check constraint rejects both null or both set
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

    # Empty step1 submission shows form error
    empty_step1 = patient_client.post(reverse("booking:step1"), {"test_ids": [], "package_ids": []})
    assert empty_step1.status_code == 200
    assert empty_step1.context["form"].errors

    # Select test then submit step2 with HOME_COLLECTION missing address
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
    # Re-cancelling cancelled appointment surfaces error message cleanly
    assert patient_client.post(cancel_url).status_code == 302

    # Reschedule past/blocked status raises InvalidTransition
    with pytest.raises(InvalidTransition):
        reschedule_appointment(appt, future_slot.pk)
