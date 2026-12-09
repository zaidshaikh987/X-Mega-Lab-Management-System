"""Write operations for managing appointment time slots."""

import logging
from dataclasses import dataclass
from datetime import date, time

from django.db import transaction
from django.db.models import ProtectedError

from core.exceptions import AppError
from scheduling.models import TimeSlot

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SlotPayload:
    """Input attributes required to create or update a TimeSlot."""

    slot_date: date
    start_time: time
    end_time: time
    max_bookings: int
    is_active: bool


def save_slot(payload: SlotPayload, instance: TimeSlot | None = None) -> TimeSlot:
    """Create or update a time slot inside an atomic transaction."""
    with transaction.atomic():
        target = instance or TimeSlot()
        target.slot_date = payload.slot_date
        target.start_time = payload.start_time
        target.end_time = payload.end_time
        target.max_bookings = payload.max_bookings
        target.is_active = payload.is_active
        target.full_clean()
        target.save()
        logger.info("TimeSlot saved slot_id=%s date=%s", target.pk, target.slot_date)
        return target


def delete_slot(slot: TimeSlot) -> None:
    """Delete a time slot if no appointments reference it."""
    try:
        with transaction.atomic():
            slot_id = slot.pk
            slot.delete()
            logger.info("TimeSlot deleted slot_id=%s", slot_id)
    except ProtectedError as exc:
        raise AppError(
            "This slot already has appointments. Deactivate it instead of deleting."
        ) from exc
