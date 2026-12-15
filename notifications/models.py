"""Notification model persisting delivered and failed Email & SMS alerts."""

from django.conf import settings
from django.db import models

from core.choices import NotificationChannel


class Notification(models.Model):
    """Audit record of an Email or SMS notification dispatched to a user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    appointment = models.ForeignKey(
        "booking.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )
    channel = models.CharField(
        max_length=12,
        choices=NotificationChannel.choices,
        default=NotificationChannel.EMAIL,
        db_index=True,
    )
    recipient = models.CharField(max_length=120, blank=True, default="")
    kind = models.CharField(max_length=50, db_index=True)
    message = models.TextField()
    status = models.CharField(max_length=20, default="SENT", db_index=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]
        indexes = [
            models.Index(fields=["user", "kind"]),
            models.Index(fields=["channel", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.channel} {self.kind} -> {self.recipient or self.user.email} ({self.status})"
