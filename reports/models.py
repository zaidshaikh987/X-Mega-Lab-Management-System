"""Report models linking diagnostic files and structured test parameters to appointments."""

from django.conf import settings
from django.db import models

from booking.models import Appointment
from reports.validators import validate_report_extension, validate_report_size


class Report(models.Model):
    """Uploaded or generated diagnostic test report belonging to a single appointment."""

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


class ReportParameter(models.Model):
    """Single factual laboratory test measurement with standard reference range."""

    report = models.ForeignKey(
        Report,
        on_delete=models.CASCADE,
        related_name="parameters",
    )
    test_name = models.CharField(max_length=120)
    parameter_name = models.CharField(max_length=120)
    observed_value = models.CharField(max_length=60)
    unit = models.CharField(max_length=40, blank=True, default="")
    reference_range = models.CharField(max_length=80)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return f"{self.test_name} — {self.parameter_name}: {self.observed_value}"
