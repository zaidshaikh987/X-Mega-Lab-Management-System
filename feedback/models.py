"""Feedback model recording patient ratings and comments per appointment."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from booking.models import Appointment


class Feedback(models.Model):
    """Patient satisfaction rating and comment for a completed appointment."""

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="feedback",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        db_index=True,
    )
    comments = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Feedback {self.rating}/5 for Appointment #{self.appointment_id}"
