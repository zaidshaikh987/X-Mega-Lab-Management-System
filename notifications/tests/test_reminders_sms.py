"""Tests for SMS channels, webhook error handling, notification center, and reminder automation."""

from datetime import datetime, time
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.core.management import call_command
from django.urls import reverse
from freezegun import freeze_time

from booking.services import BookingPayload, book_appointment
from core.choices import AppointmentStatus, CollectionType, NotificationChannel
from notifications.models import Notification
from notifications.services import (
    notify_appointment_reminder,
    send_upcoming_appointment_reminders,
)
from notifications.sms import send_sms
from tests.factories import AppointmentFactory, PatientFactory, TimeSlotFactory


@pytest.mark.django_db(transaction=True)
def test_sms_failure_isolated_and_notification_center_scoped(
    monkeypatch, client, patient_client, patient, future_slot, sample_test
):
    """Verify SMS failures do not roll back booking and /notifications/ isolates users."""

    def failing_sms(*_args, **_kwargs):
        raise OSError("SMS provider down")

    monkeypatch.setattr("notifications.services.send_sms", failing_sms)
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
    sms_row = Notification.objects.get(
        user=patient.user,
        channel=NotificationChannel.SMS,
        kind="SMS_APPOINTMENT_BOOKED",
    )
    assert sms_row.status == "FAILED"
    assert str(appt.sample_code) in sms_row.message

    list_url = reverse("notifications:list")
    own_resp = patient_client.get(list_url)
    assert own_resp.status_code == 200
    assert str(appt.sample_code).encode() in own_resp.content

    other = PatientFactory()
    client.force_login(other.user)
    other_resp = client.get(list_url)
    assert str(appt.sample_code).encode() not in other_resp.content


@pytest.mark.django_db
def test_sms_webhook_mode_and_reminder_automation(
    settings, monkeypatch, staff_client, patient, sample_test
):
    """Verify webhook SMS branch and idempotent 24h automated reminders."""
    settings.SMS_BACKEND = "webhook"
    settings.SMS_WEBHOOK_URL = "https://sms.example.test/send"

    class _FakeResp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

    monkeypatch.setattr("notifications.sms.urlopen", lambda _req, timeout=5: _FakeResp())
    assert send_sms("9876543210", "Reminder test") is True

    def _boom(_req, timeout=5):
        raise TimeoutError("timed out")

    monkeypatch.setattr("notifications.sms.urlopen", _boom)
    with pytest.raises(OSError):
        send_sms("9876543210", "Reminder test")

    settings.SMS_BACKEND = "sandbox"
    settings.SMS_WEBHOOK_URL = ""
    assert notify_appointment_reminder(999999) is None

    with freeze_time(datetime(2026, 12, 15, 9, 0, tzinfo=ZoneInfo("Asia/Kolkata"))):
        near_slot = TimeSlotFactory(
            slot_date=datetime(2026, 12, 15, tzinfo=ZoneInfo("Asia/Kolkata")).date(),
            start_time=time(15, 0),
            end_time=time(15, 30),
        )
        far_slot = TimeSlotFactory(
            slot_date=datetime(2026, 12, 20, tzinfo=ZoneInfo("Asia/Kolkata")).date(),
            start_time=time(10, 0),
            end_time=time(10, 30),
        )
        near_appt = AppointmentFactory(
            patient=patient,
            slot=near_slot,
            status=AppointmentStatus.CONFIRMED,
        )
        AppointmentFactory(patient=patient, slot=far_slot, status=AppointmentStatus.CONFIRMED)

        mail.outbox.clear()
        sent = send_upcoming_appointment_reminders(hours_ahead=24)
        assert sent == 1
        assert len(mail.outbox) == 1
        assert (
            Notification.objects.filter(appointment=near_appt, kind="APPOINTMENT_REMINDER").count()
            == 1
        )
        assert send_upcoming_appointment_reminders(hours_ahead=24) == 0

        # Management command and staff POST view execute cleanly
        call_command("send_reminders", hours=24)
        resp = staff_client.post(reverse("notifications:send_reminders"))
        assert resp.status_code == 302
