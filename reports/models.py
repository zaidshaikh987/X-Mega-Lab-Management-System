"""Report model linking diagnostic files to appointments."""

from django.conf import settings
from django.db import models

from booking.models import Appointment
from reports.validators import validate_report_extension, validate_report_size


class Report(models.Model):
    """Uploaded diagnostic test report belonging to a single appointment."""

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="report",
    )
    file = models.FileField(
        upload_to="reports/%Y/%m/",
        validators=[validate_report_extension, validate_report_size],
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="uploaded_reports",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"Report for Appointment #{self.appointment_id}"
