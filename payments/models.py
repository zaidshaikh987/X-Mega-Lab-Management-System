"""Payment models tracking appointment billing, gateway channel, idempotency, and refunds."""

from django.db import models

from booking.models import Appointment
from core.choices import GatewayMethod, PaymentMode, PaymentStatus
from core.utils import format_currency


class Payment(models.Model):
    """One-to-one payment settlement record for an appointment."""

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    mode = models.CharField(max_length=20, choices=PaymentMode.choices)
    gateway_method = models.CharField(
        max_length=20,
        choices=GatewayMethod.choices,
        default=GatewayMethod.CASH,
    )
    gateway_note = models.CharField(max_length=120, blank=True, default="")
    transaction_ref = models.CharField(max_length=40, unique=True, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING,
        db_index=True,
    )
    idempotency_key = models.CharField(max_length=64, unique=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"Payment #{self.pk or 'new'} ({self.status}) for Appointment #{self.appointment_id}"

    @property
    def formatted_amount(self) -> str:
        """Return display payment amount with currency suffix."""
        return format_currency(self.amount)
