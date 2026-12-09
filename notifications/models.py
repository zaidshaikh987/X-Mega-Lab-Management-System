"""Notification model persisting delivered and failed email alerts."""

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """Audit record of an email notification sent to a user."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    kind = models.CharField(max_length=50, db_index=True)
    message = models.TextField()
    status = models.CharField(max_length=20, default="SENT", db_index=True)
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sent_at"]
        indexes = [
            models.Index(fields=["user", "kind"]),
        ]

    def __str__(self) -> str:
        return f"{self.kind} -> {self.user.email} ({self.status})"
