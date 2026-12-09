"""Post-commit domain signals fanning out appointment events to notifications."""

from django.dispatch import Signal, receiver

from notifications.services import (
    notify_appointment_booked,
    notify_appointment_rescheduled,
    notify_status_changed,
)

appointment_booked = Signal()
appointment_rescheduled = Signal()
appointment_status_changed = Signal()


@receiver(appointment_booked)
def on_appointment_booked(sender, appointment_id: int, **_kwargs) -> None:
    """Trigger confirmation email after booking transaction commits."""
    notify_appointment_booked(appointment_id)


@receiver(appointment_rescheduled)
def on_appointment_rescheduled(sender, appointment_id: int, **_kwargs) -> None:
    """Trigger reschedule email after slot update transaction commits."""
    notify_appointment_rescheduled(appointment_id)


@receiver(appointment_status_changed)
def on_appointment_status_changed(sender, appointment_id: int, **_kwargs) -> None:
    """Trigger status or report-ready email after transition commits."""
    notify_status_changed(appointment_id)
