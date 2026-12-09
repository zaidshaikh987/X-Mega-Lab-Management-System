"""Email rendering, isolated SMTP delivery, and Notification audit logging."""

import logging
import smtplib
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from booking.models import Appointment
from core.choices import AppointmentStatus
from notifications.models import Notification

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MailSpec:
    """Specification for an appointment email notification."""

    kind: str
    subject: str
    template_name: str


def _dispatch_email(appointment: Appointment, spec: MailSpec) -> Notification:
    """Render body, attempt SMTP delivery safely, and record one Notification row."""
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
        kind=spec.kind,
        message=body,
        status=status,
    )


def _load_appointment(appointment_id: int) -> Appointment | None:
    """Load appointment with patient user and slot for email templates."""
    return (
        Appointment.objects.select_related("patient__user", "slot")
        .filter(pk=appointment_id)
        .first()
    )


def notify_appointment_booked(appointment_id: int) -> Notification | None:
    """Send booking confirmation email with date, slot, and total."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    spec = MailSpec(
        kind="APPOINTMENT_BOOKED",
        subject=f"CityLab Diagnostics — Appointment #{appointment.pk} booked",
        template_name="mail/appointment_booked.txt",
    )
    return _dispatch_email(appointment, spec)


def notify_appointment_rescheduled(appointment_id: int) -> Notification | None:
    """Send reschedule notification email with updated slot details."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    spec = MailSpec(
        kind="APPOINTMENT_RESCHEDULED",
        subject=f"CityLab Diagnostics — Appointment #{appointment.pk} rescheduled",
        template_name="mail/appointment_rescheduled.txt",
    )
    return _dispatch_email(appointment, spec)


def notify_status_changed(appointment_id: int) -> Notification | None:
    """Send report-ready or general status-change email for an appointment."""
    appointment = _load_appointment(appointment_id)
    if appointment is None:
        return None
    if appointment.status == AppointmentStatus.REPORT_READY:
        spec = MailSpec(
            kind="REPORT_READY",
            subject=f"CityLab Diagnostics — Report ready for Appointment #{appointment.pk}",
            template_name="mail/report_ready.txt",
        )
    else:
        spec = MailSpec(
            kind="STATUS_CHANGED",
            subject=(
                f"CityLab Diagnostics — Appointment #{appointment.pk} "
                f"{appointment.get_status_display()}"
            ),
            template_name="mail/status_changed.txt",
        )
    return _dispatch_email(appointment, spec)
