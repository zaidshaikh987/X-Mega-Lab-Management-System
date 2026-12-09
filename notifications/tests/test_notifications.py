"""Tests covering T-3.6 Notifications email dispatch, persistence, and SMTP failure isolation."""

import smtplib
from datetime import date, time, timedelta

import pytest
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from booking.models import Appointment
from booking.services import (
    BookingPayload,
    book_appointment,
    collect_sample,
    confirm_appointment,
    reschedule_appointment,
    start_processing,
)
from core.choices import AppointmentStatus, CollectionType
from notifications.models import Notification
from reports.services import upload_report
from tests.factories import AppointmentFactory, TimeSlotFactory


@pytest.mark.django_db(transaction=True)
def test_booking_sends_one_email_with_date_slot_and_total(patient, future_slot, sample_test):
    """T-3.6.1 & T-3.6.3: Booking sends one email with date, slot, and total and logs 1 row."""
    mail.outbox.clear()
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
    assert len(mail.outbox) == 1
    sent = mail.outbox[0]
    assert patient.user.email in sent.to
    assert str(future_slot.slot_date) in sent.body
    assert "350.00 INR" in sent.body
    assert Notification.objects.filter(user=patient.user, kind="APPOINTMENT_BOOKED").count() == 1
    assert str(appt.pk) in sent.subject


@pytest.mark.django_db(transaction=True)
def test_reschedule_status_change_and_report_ready_each_send_one_email(
    settings, tmp_path, patient, staff, future_slot
):
    """T-3.6.2 & T-3.6.3: Reschedule, status transitions, and report ready send 1 email each."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(patient=patient, slot=future_slot)
    new_slot = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=5),
        start_time=time(14, 0),
        end_time=time(14, 30),
    )

    mail.outbox.clear()
    reschedule_appointment(appt, new_slot.pk)
    assert len(mail.outbox) == 1
    assert Notification.objects.filter(kind="APPOINTMENT_RESCHEDULED").count() == 1

    mail.outbox.clear()
    confirm_appointment(appt)
    assert len(mail.outbox) == 1
    assert Notification.objects.filter(kind="STATUS_CHANGED").count() == 1

    mail.outbox.clear()
    collect_sample(appt)
    start_processing(appt)
    assert len(mail.outbox) == 2

    mail.outbox.clear()
    pdf = SimpleUploadedFile("res.pdf", b"%PDF-1.4 ready", content_type="application/pdf")
    upload_report(appt, pdf, staff.user)
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.REPORT_READY
    assert len(mail.outbox) == 1
    assert Notification.objects.filter(kind="REPORT_READY").count() == 1


@pytest.mark.django_db(transaction=True)
def test_email_failure_does_not_roll_back_booking(monkeypatch, patient, future_slot, sample_test):
    """T-3.6.4: SMTP failure leaves booking committed and records FAILED notification."""

    def broken_send(*_args, **_kwargs):
        raise smtplib.SMTPException("SMTP unreachable")

    monkeypatch.setattr("notifications.services.send_mail", broken_send)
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
    assert Appointment.objects.filter(pk=appt.pk).exists()
    notif = Notification.objects.get(user=patient.user, kind="APPOINTMENT_BOOKED")
    assert notif.status == "FAILED"
    assert "APPOINTMENT_BOOKED" in str(notif)


@pytest.mark.django_db
def test_missing_appointment_notification_noops():
    """Return None gracefully when notification target appointment is missing."""
    from notifications.services import (
        notify_appointment_booked,
        notify_appointment_rescheduled,
        notify_status_changed,
    )

    assert notify_appointment_booked(999999) is None
    assert notify_appointment_rescheduled(999999) is None
    assert notify_status_changed(999999) is None
