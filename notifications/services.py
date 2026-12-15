"""Email and SMS rendering, isolated delivery, reminder automation, and audit logs."""

import logging
import smtplib
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

from booking.models import Appointment
from core.choices import AppointmentStatus, NotificationChannel
from notifications.models import Notification
from notifications.sms import send_sms

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MailSpec:
    """Specification for an appointment Email + SMS notification."""

    kind: str
    sms_kind: str
    subject: str
    template_name: str
    sms_summary: str


def _dispatch_email(appointment: Appointment, spec: MailSpec) -> Notification:
    """Render body, attempt SMTP delivery safely, and record one EMAIL Notification row."""
    body = render_to_string(spec.template_name, {"appointment": appointment})
    recipient = appointment.patient.user.email
    status = "SENT"
    try:
        send_mail(
            subject=spec.subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
    except (smtplib.SMTPException, OSError, ConnectionError, TimeoutError):
        status = "FAILED"
        logger.exception(
            "Email delivery failed appointment_id=%s user_id=%s kind=%s",
            appointment.pk,
            appointment.patient.user_id,
            spec.kind,
        )
    return Notification.objects.create(
        user=appointment.patient.user,
        appointment=appointment,
        channel=NotificationChannel.EMAIL,
        recipient=recipient,
        kind=spec.kind,
        message=body,
        status=status,
    )


def _dispatch_sms(appointment: Appointment, spec: MailSpec) -> Notification:
    """Attempt SMS delivery safely and record one SMS Notification row."""
    mobile = appointment.patient.user.mobile
    status = "SENT"
    try:
        delivered = send_sms(mobile, spec.sms_summary)
        if not delivered:
            status = "FAILED"
    except (OSError, ConnectionError, TimeoutError, ValueError):
        status = "FAILED"
        logger.exception(
            "SMS delivery failed appointment_id=%s user_id=%s kind=%s",
            appointment.pk,
            appointment.patient.user_id,
            spec.sms_kind,
        )
    return Notification.objects.create(
        user=appointment.patient.user,
        appointment=appointment,
        channel=NotificationChannel.SMS,
        recipient=mobile,
        kind=spec.sms_kind,
        message=spec.sms_summary,
        status=status,
    )


def _dispatch_all_channels(appointment: Appointment, spec: MailSpec) -> Notification:
    """Send email and SMS notifications independently without rolling back caller."""
    email_row = _dispatch_email(appointment, spec)
    _dispatch_sms(appointment, spec)
    return email_row


def _load_appointment(appointment_id: int) -> Appointment | None:
    """Load appointment with patient user, slot, and assigned staff for notifications."""
    return (
        Appointment.objects.select_related("patient__user", "slot", "assigned_staff__user")
        .filter(pk=appointment_id)
        .first()
    )


def notify_appointment_booked(appointment_id: int) -> Notification | None:
    """Send booking confirmation Email and SMS with date, slot, and total."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    spec = MailSpec(
        kind="APPOINTMENT_BOOKED",
        sms_kind="SMS_APPOINTMENT_BOOKED",
        subject=f"CityLab Diagnostics — Appointment #{appointment.pk} booked",
        template_name="mail/appointment_booked.txt",
        sms_summary=(
            f"CityLab: Appointment #{appointment.pk} ({appointment.sample_code}) booked for "
            f"{appointment.slot.display_label}. Total {appointment.formatted_total}."
        ),
    )
    return _dispatch_all_channels(appointment, spec)


def notify_appointment_rescheduled(appointment_id: int) -> Notification | None:
    """Send reschedule Email and SMS with updated slot details."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    spec = MailSpec(
        kind="APPOINTMENT_RESCHEDULED",
        sms_kind="SMS_APPOINTMENT_RESCHEDULED",
        subject=f"CityLab Diagnostics — Appointment #{appointment.pk} rescheduled",
        template_name="mail/appointment_rescheduled.txt",
        sms_summary=(
            f"CityLab: Appointment #{appointment.pk} moved to {appointment.slot.display_label}."
        ),
    )
    return _dispatch_all_channels(appointment, spec)


def notify_status_changed(appointment_id: int) -> Notification | None:
    """Send report-ready or status-change Email and SMS for an appointment."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    if appointment.status == AppointmentStatus.REPORT_READY:
        spec = MailSpec(
            kind="REPORT_READY",
            sms_kind="SMS_REPORT_READY",
            subject=f"CityLab Diagnostics — Report ready for Appointment #{appointment.pk}",
            template_name="mail/report_ready.txt",
            sms_summary=(
                f"CityLab: Report ready for sample {appointment.sample_code} "
                f"(Appointment #{appointment.pk}). Sign in to download your PDF report."
            ),
        )
    else:
        spec = MailSpec(
            kind="STATUS_CHANGED",
            sms_kind="SMS_STATUS_CHANGED",
            subject=(
                f"CityLab Diagnostics — Appointment #{appointment.pk} "
                f"{appointment.get_status_display()}"
            ),
            template_name="mail/status_changed.txt",
            sms_summary=(
                f"CityLab: Appointment #{appointment.pk} ({appointment.sample_code}) "
                f"is now {appointment.get_status_display()}."
            ),
        )
    return _dispatch_all_channels(appointment, spec)


def notify_appointment_reminder(appointment_id: int) -> Notification | None:
    """Send upcoming appointment reminder Email and SMS."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    spec = MailSpec(
        kind="APPOINTMENT_REMINDER",
        sms_kind="SMS_APPOINTMENT_REMINDER",
        subject=f"CityLab Diagnostics — Reminder for Appointment #{appointment.pk}",
        template_name="mail/appointment_reminder.txt",
        sms_summary=(
            f"CityLab Reminder: Sample {appointment.sample_code} scheduled for "
            f"{appointment.slot.display_label} ({appointment.get_collection_type_display()})."
        ),
    )
    return _dispatch_all_channels(appointment, spec)


def send_upcoming_appointment_reminders(hours_ahead: int = 24) -> int:
    """Send idempotent Email+SMS reminders for active appointments starting within window."""
    now = timezone.localtime()
    cutoff = now + timedelta(hours=hours_ahead)
    candidates = Appointment.objects.select_related("patient__user", "slot").filter(
        status__in=(AppointmentStatus.BOOKED, AppointmentStatus.CONFIRMED),
        slot__slot_date__gte=now.date(),
        slot__slot_date__lte=cutoff.date(),
    )
    sent_count = 0
    for appt in candidates:
        slot_dt = timezone.make_aware(
            datetime.combine(appt.slot.slot_date, appt.slot.start_time),
            now.tzinfo,
        )
        if not (now <= slot_dt <= cutoff):
            continue
        already_reminded = Notification.objects.filter(
            appointment=appt,
            kind="APPOINTMENT_REMINDER",
        ).exists()
        if already_reminded:
            continue
        notify_appointment_reminder(appt.pk)
        sent_count += 1
    return sent_count
