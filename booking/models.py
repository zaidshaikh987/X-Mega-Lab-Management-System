"""Booking models for laboratory appointments, items, and sample tracking events."""

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from accounts.models import LabStaff, Patient
from catalog.models import Test, TestPackage
from core.choices import AppointmentStatus, CollectionType
from core.utils import format_currency
from scheduling.models import TimeSlot


def generate_sample_code() -> str:
    """Generate a unique human-readable laboratory sample code."""
    stamp = timezone.localdate().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    return f"CLB-{stamp}-{suffix}"


class Appointment(models.Model):
    """Scheduled laboratory appointment with snapshotted total amount."""

    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.PROTECT,
        related_name="appointments",
    )
    collection_type = models.CharField(
        max_length=20,
        choices=CollectionType.choices,
        default=CollectionType.LAB_VISIT,
    )
    address = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.BOOKED,
        db_index=True,
    )
    sample_code = models.CharField(
        max_length=24,
        unique=True,
        default=generate_sample_code,
        db_index=True,
    )
    tracking_token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        db_index=True,
    )
    assigned_staff = models.ForeignKey(
        LabStaff,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_appointments",
    )
    estimated_arrival = models.DateTimeField(null=True, blank=True)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    booked_at = models.DateTimeField(auto_now_add=True, db_index=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-booked_at"]
        indexes = [
            models.Index(fields=["patient", "booked_at"]),
            models.Index(fields=["status", "booked_at"]),
        ]

    def __str__(self) -> str:
        return f"Appointment #{self.pk or 'new'} — {self.patient.full_name}"

    def clean(self) -> None:
        """Require a non-blank address whenever home collection is chosen."""
        super().clean()
        if self.collection_type == CollectionType.HOME_COLLECTION and not self.address.strip():
            raise ValidationError(
                {"address": "Please enter a home address for home sample collection."}
            )

    @property
    def formatted_total(self) -> str:
        """Return display total with currency suffix."""
        return format_currency(self.total_amount)

    @property
    def progress_percent(self) -> int:
        """Return lifecycle completion percentage for patient history cards."""
        scale = {
            AppointmentStatus.BOOKED: 15,
            AppointmentStatus.CONFIRMED: 35,
            AppointmentStatus.SAMPLE_COLLECTED: 55,
            AppointmentStatus.PROCESSING: 75,
            AppointmentStatus.REPORT_READY: 92,
            AppointmentStatus.COMPLETED: 100,
            AppointmentStatus.CANCELLED: 100,
        }
        return scale.get(self.status, 15)

    @property
    def history_bucket(self) -> str:
        """Return filter tab category for patient appointment history."""
        if self.status == AppointmentStatus.CANCELLED:
            return "cancelled"
        if self.status in (AppointmentStatus.REPORT_READY, AppointmentStatus.COMPLETED):
            return "ready"
        return "upcoming"


class AppointmentItem(models.Model):
    """Single snapshotted test or health package attached to an appointment."""

    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.CASCADE,
        related_name="items",
    )
    test = models.ForeignKey(
        Test,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="appointment_items",
    )
    package = models.ForeignKey(
        TestPackage,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="appointment_items",
    )
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                check=(
                    (models.Q(test__isnull=False) & models.Q(package__isnull=True))
                    | (models.Q(test__isnull=True) & models.Q(package__isnull=False))
                ),
                name="booking_item_exactly_one_target",
            ),
        ]

    def __str__(self) -> str:
        return self.item_name

    def clean(self) -> None:
        """Ensure exactly one of test or package is populated."""
        super().clean()
        if bool(self.test_id) == bool(self.package_id):
            raise ValidationError("An appointment item must reference either a test or a package.")

    @property
    def item_name(self) -> str:
        """Return the underlying test or package title."""
        if self.test_id:
            return self.test.name
        if self.package_id:
            return self.package.name
        return "Item"

    @property
    def formatted_price(self) -> str:
        """Return formatted unit price with currency suffix."""
        return format_currency(self.unit_price)


class SampleTrackingEvent(models.Model):
    """Timestamped lifecycle milestone recorded for sample & home collection tracking."""

    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.CASCADE,
        related_name="events",
    )
    stage = models.CharField(max_length=24, db_index=True)
    title = models.CharField(max_length=80)
    note = models.TextField(blank=True, default="")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sample_events",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.stage} — Appointment #{self.appointment_id}"
