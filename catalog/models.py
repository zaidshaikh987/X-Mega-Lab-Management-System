"""Catalog models for diagnostic tests and bundled health packages."""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models

from core.utils import format_currency


class Test(models.Model):
    """Individual diagnostic laboratory test offered to patients."""

    name = models.CharField(max_length=150, unique=True)
    category = models.CharField(max_length=80, db_index=True)
    sample_type = models.CharField(max_length=80, db_index=True)
    fasting_required = models.BooleanField(default=False)
    fasting_hours = models.PositiveSmallIntegerField(null=True, blank=True)
    report_time = models.CharField(max_length=80)
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    preparation_notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(price__gt=Decimal("0.00")),
                name="catalog_test_price_gt_zero",
            ),
        ]
        indexes = [
            models.Index(fields=["is_active", "category"]),
            models.Index(fields=["is_active", "sample_type"]),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def formatted_price(self) -> str:
        """Return display price with currency suffix."""
        return format_currency(self.price)


class TestPackage(models.Model):
    """Bundled group of diagnostic tests offered at a single package price."""

    name = models.CharField(max_length=150, unique=True)
    description = models.TextField(blank=True, default="")
    price = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    is_active = models.BooleanField(default=True, db_index=True)
    tests = models.ManyToManyField(Test, related_name="packages")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                check=models.Q(price__gt=Decimal("0.00")),
                name="catalog_package_price_gt_zero",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def formatted_price(self) -> str:
        """Return display price with currency suffix."""
        return format_currency(self.price)
