"""Read queries for appointment time slots and capacity availability."""

from datetime import date

from django.apps import apps
from django.db.models import Count, Q, QuerySet
from django.shortcuts import get_object_or_404
from django.utils import timezone

from core.choices import AppointmentStatus
from scheduling.models import TimeSlot


def _with_booked_counts(qs: QuerySet[TimeSlot]) -> QuerySet[TimeSlot]:
    """Annotate active booking counts when booking app is installed."""
    if not apps.is_installed("booking"):
        return qs
    return qs.annotate(
        _active_booked_count=Count(
            "appointments",
            filter=~Q(appointments__status=AppointmentStatus.CANCELLED),
        )
    )


def list_slots(slot_date: date | None = None, include_inactive: bool = True) -> QuerySet[TimeSlot]:
    """Return time slots filtered optionally by date and active status."""
    qs = _with_booked_counts(TimeSlot.objects.all())
    if not include_inactive:
        qs = qs.filter(is_active=True)
    if slot_date is not None:
        qs = qs.filter(slot_date=slot_date)
    return qs


def list_upcoming_open_slots(from_date: date | None = None) -> list[TimeSlot]:
    """Return active slots from today onward that still have open capacity."""
    start_day = from_date or date.today()
    qs = _with_booked_counts(TimeSlot.objects.filter(is_active=True, slot_date__gte=start_day))
    return [slot for slot in qs if not slot.is_full]


def get_booking_slots_queryset() -> QuerySet[TimeSlot]:
    """Return active future slots (excluding past times today) with booked counts."""
    now = timezone.localtime()
    qs = TimeSlot.objects.filter(is_active=True).filter(
        Q(slot_date__gt=now.date()) | Q(slot_date=now.date(), start_time__gt=now.time())
    )
    return _with_booked_counts(qs).order_by("slot_date", "start_time")


def get_slot_or_404(pk: int) -> TimeSlot:
    """Return a TimeSlot by primary key or raise 404."""
    return get_object_or_404(_with_booked_counts(TimeSlot.objects.all()), pk=pk)
