"""Sample lifecycle timeline, QR payload rendering, and home-collection tracking."""

import logging
from dataclasses import dataclass
from datetime import datetime

from django.apps import apps
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import LabStaff
from booking.models import Appointment, SampleTrackingEvent
from core.choices import AppointmentStatus, CollectionType
from core.exceptions import InvalidTransition
from core.utils import render_qr_svg

logger = logging.getLogger(__name__)

LIFECYCLE_STAGES = [
    (AppointmentStatus.BOOKED, "Appointment booked"),
    (AppointmentStatus.CONFIRMED, "Confirmed by lab"),
    (AppointmentStatus.SAMPLE_COLLECTED, "Sample collected"),
    (AppointmentStatus.PROCESSING, "In laboratory processing"),
    (AppointmentStatus.REPORT_READY, "Report ready"),
    (AppointmentStatus.COMPLETED, "Completed"),
]

STAGE_RANK = {code: idx for idx, (code, _) in enumerate(LIFECYCLE_STAGES)}


@dataclass(frozen=True)
class LifecycleStep:
    """Computed visual step state for patient and staff lifecycle trackers."""

    code: str
    label: str
    is_done: bool
    is_current: bool
    timestamp: datetime | None


@dataclass(frozen=True)
class HomeAssignmentPayload:
    """Inputs required to assign a phlebotomist and ETA to a home visit."""

    appointment: Appointment
    staff: LabStaff
    estimated_arrival: datetime | None
    note: str = ""
    actor_user: object | None = None


def record_tracking_event(
    appointment: Appointment,
    stage: str,
    title: str,
    note: str = "",
    actor=None,
) -> SampleTrackingEvent:
    """Persist one timestamped lifecycle event for an appointment."""
    return SampleTrackingEvent.objects.create(
        appointment=appointment,
        stage=stage,
        title=title,
        note=note.strip(),
        actor=actor,
    )


def build_tracking_url(appointment: Appointment, request=None) -> str:
    """Build relative or absolute QR tracking URL for an appointment."""
    path = reverse("booking:track", kwargs={"token": appointment.tracking_token})
    if request is not None:
        return request.build_absolute_uri(path)
    return path


def build_appointment_qr_svg(appointment: Appointment, request=None) -> str:
    """Render an inline SVG QR code encoding the sample tracking URL."""
    payload = build_tracking_url(appointment, request=request)
    return render_qr_svg(payload, scale=4)


def build_lifecycle_steps(appointment: Appointment) -> list[LifecycleStep]:
    """Assemble ordered milestone statuses and event timestamps without template math."""
    event_times: dict[str, datetime] = {}
    for event in appointment.events.all():
        event_times.setdefault(event.stage, event.created_at)
    event_times.setdefault(AppointmentStatus.BOOKED, appointment.booked_at)
    if appointment.confirmed_at and AppointmentStatus.CONFIRMED not in event_times:
        event_times[AppointmentStatus.CONFIRMED] = appointment.confirmed_at

    if appointment.status == AppointmentStatus.CANCELLED:
        return [
            LifecycleStep(
                code=code,
                label=label,
                is_done=code in event_times,
                is_current=False,
                timestamp=event_times.get(code),
            )
            for code, label in LIFECYCLE_STAGES
        ]

    current_rank = STAGE_RANK.get(appointment.status, 0)
    steps: list[LifecycleStep] = []
    for idx, (code, label) in enumerate(LIFECYCLE_STAGES):
        steps.append(
            LifecycleStep(
                code=code,
                label=label,
                is_done=idx < current_rank,
                is_current=idx == current_rank,
                timestamp=event_times.get(code),
            )
        )
    return steps


def _notify_home_dispatch(appointment_id: int) -> None:
    """Dispatch post-commit home-collection update if notifications is installed."""
    if not apps.is_installed("notifications"):
        return
    from notifications import signals as notif_signals

    transaction.on_commit(
        lambda: notif_signals.appointment_status_changed.send(
            sender=Appointment, appointment_id=appointment_id
        )
    )


def assign_home_collection(payload: HomeAssignmentPayload) -> Appointment:
    """Assign phlebotomist staff and ETA for an active HOME_COLLECTION appointment."""
    appointment = payload.appointment
    if appointment.collection_type != CollectionType.HOME_COLLECTION:
        raise InvalidTransition("Staff dispatch applies only to home collection appointments.")
    if appointment.status in (AppointmentStatus.COMPLETED, AppointmentStatus.CANCELLED):
        raise InvalidTransition(f"Cannot assign staff when status is {appointment.status}.")

    with transaction.atomic():
        appointment.assigned_staff = payload.staff
        appointment.estimated_arrival = payload.estimated_arrival
        appointment.save(update_fields=["assigned_staff", "estimated_arrival"])
        eta_text = (
            timezone.localtime(payload.estimated_arrival).strftime("%d %b %Y, %I:%M %p")
            if payload.estimated_arrival
            else "To be confirmed"
        )
        note_parts = [f"Assigned: {payload.staff.designation}", f"ETA: {eta_text}"]
        if payload.note.strip():
            note_parts.append(payload.note.strip())
        record_tracking_event(
            appointment=appointment,
            stage="HOME_DISPATCH",
            title="Phlebotomist assigned for home visit",
            note=" | ".join(note_parts),
            actor=payload.actor_user,
        )
        logger.info(
            "Home collection assigned appointment_id=%s staff_id=%s",
            appointment.pk,
            payload.staff.pk,
        )
        _notify_home_dispatch(appointment.pk)
        return appointment
