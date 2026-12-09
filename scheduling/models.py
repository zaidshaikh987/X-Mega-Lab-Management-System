"""Scheduling models for appointment time slots and capacity tracking."""

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models

from core.choices import AppointmentStatus


class TimeSlot(models.Model):
    """Bookable 30-minute laboratory appointment window."""

    slot_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    max_bookings = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slot_date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["slot_date", "start_time"],
                name="scheduling_unique_slot_date_start",
            ),
        ]
        indexes = [
            models.Index(fields=["slot_date", "is_active"]),
        ]

    def __str__(self) -> str:
        start = self.start_time.strftime("%I:%M %p").lstrip("0") if self.start_time else ""
        end = self.end_time.strftime("%I:%M %p").lstrip("0") if self.end_time else ""
        return f"{self.slot_date} ({start} - {end})"

    def clean(self) -> None:
        """Ensure slot end time is strictly after start time."""
        super().clean()
        if self.start_time and self.end_time and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "End time must be after start time."})

    @property
    def booked_count(self) -> int:
        """Return count of non-cancelled appointments occupying this slot."""
        annotated = getattr(self, "_active_booked_count", None)
        if annotated is not None:
            return int(annotated)
        if not hasattr(self, "appointments"):
            return 0
        return self.appointments.exclude(status=AppointmentStatus.CANCELLED).count()

    @property
    def remaining_capacity(self) -> int:
        """Return remaining booking seats available in this slot."""
        return max(0, self.max_bookings - self.booked_count)

    @property
    def is_full(self) -> bool:
        """Return True when booked appointments have reached max capacity."""
        return self.booked_count >= self.max_bookings
