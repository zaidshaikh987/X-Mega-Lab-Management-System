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


@pytest.mark.django_db
def test_ajax_cart_toggle_and_wizard_metadata_attributes(patient_client, future_slot, sample_test):
    """AJAX cart endpoint toggles tests/packages cleanly and Step 2 outputs slot metadata."""
    pkg = TestPackageFactory(price=Decimal("800.00"))
    cart_url = reverse("booking:cart_add")

    add_resp = patient_client.post(
        cart_url,
        {"test_id": sample_test.pk, "action": "toggle"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert add_resp.status_code == 200
    add_json = add_resp.json()
    assert add_json["ok"] is True
    assert add_json["in_cart"] is True
    assert add_json["cart_count"] == 1

    pkg_resp = patient_client.post(
        cart_url,
        {"package_id": pkg.pk, "action": "toggle"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert pkg_resp.json()["cart_count"] == 2
    assert pkg_resp.json()["cart_total"] == "1,150.00 INR"

    rem_resp = patient_client.post(
        cart_url,
        {"test_id": sample_test.pk, "action": "toggle"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    rem_json = rem_resp.json()
    assert rem_json["in_cart"] is False
    assert rem_json["cart_count"] == 1

    step1_html = patient_client.get(reverse("booking:step1")).content.decode("utf-8")
    assert "data-search=" in step1_html

    step2_html = patient_client.get(reverse("booking:step2")).content.decode("utf-8")
    assert f'data-slot-date="{future_slot.slot_date.isoformat()}"' in step2_html
    assert 'data-full="0"' in step2_html


@pytest.mark.django_db
def test_patient_ui_helpers_ranges_progress_and_staff_queue_counts(
    patient_client, staff_client, patient, staff, future_slot
):
    """Verify cart fasting payload, history helpers, factual parameter gauges, and staff counts."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from reports.models import Report, ReportParameter
    from tests.factories import TestFactory

    fasting_test = TestFactory(name="Lipid Fast", fasting_required=True, fasting_hours=12)
    pkg = TestPackageFactory(name="Lipid Panel")
    pkg.tests.add(fasting_test)

    ajax_resp = patient_client.post(
        reverse("booking:cart_add"),
        {"package_id": pkg.pk, "action": "toggle"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    data = ajax_resp.json()
    assert data["cart_max_fasting"] == 12
    assert len(data["cart_items"]) == 1

    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.REPORT_READY
    )
    assert appt.progress_percent == 92
    assert appt.history_bucket == "ready"

    cancelled = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.CANCELLED
    )
    assert cancelled.history_bucket == "cancelled"

    report = Report.objects.create(
        appointment=appt,
        file=SimpleUploadedFile("r.pdf", b"%PDF-1.4 ok", content_type="application/pdf"),
        uploaded_by=staff.user,
    )
    ReportParameter.objects.create(
        report=report,
        test_name="CBC",
        parameter_name="Hemoglobin",
        observed_value="13.8",
        unit="g/dL",
        reference_range="12.0 - 15.5",
        sort_order=0,
    )
    ReportParameter.objects.create(
        report=report,
        test_name="Lipid",
        parameter_name="HDL",
        observed_value="35",
        unit="mg/dL",
        reference_range="40 - 60",
        sort_order=1,
    )
    ReportParameter.objects.create(
        report=report,
        test_name="Sugar",
        parameter_name="Glucose",
        observed_value="145",
        unit="mg/dL",
        reference_range="70 - 99",
        sort_order=2,
    )
    ReportParameter.objects.create(
        report=report,
        test_name="Urine",
        parameter_name="Ketones",
        observed_value="Negative",
        unit="",
        reference_range="Negative",
        sort_order=3,
    )

    detail_resp = patient_client.get(reverse("booking:detail", kwargs={"pk": appt.pk}))
    assert detail_resp.status_code == 200
    assert b"Within reference range" in detail_resp.content
    assert b"Below reference range" in detail_resp.content
    assert b"Above reference range" in detail_resp.content

    queue_resp = staff_client.get(reverse("staff:queue"), {"all": "1"})
    assert queue_resp.context["queue_counts"]["ready"] == 1
    assert queue_resp.context["queue_counts"]["total"] == 2
