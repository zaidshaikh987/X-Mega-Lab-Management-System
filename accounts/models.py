"""Account domain models for User, Patient, and LabStaff."""

from datetime import date

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models

from accounts.managers import UserManager
from core.choices import Gender, Role
from core.validators import validate_mobile


class User(AbstractUser):
    """Application user supporting Patient, Lab Staff, and Admin roles."""

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=15,
        choices=Role.choices,
        default=Role.PATIENT,
        db_index=True,
    )
    mobile = models.CharField(
        max_length=15,
        unique=True,
        validators=[validate_mobile],
    )
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()

    REQUIRED_FIELDS = ["email", "mobile"]

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class Patient(models.Model):
    """Patient demographic and contact profile linked one-to-one with User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )
    full_name = models.CharField(max_length=150, db_index=True)
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(
        max_length=10,
        choices=Gender.choices,
        default=Gender.OTHER,
    )
    address = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]

    def __str__(self) -> str:
        return self.full_name

    @property
    def age(self) -> int | None:
        """Return computed age in full years or None when date of birth is unset."""
        if self.dob is None:
            return None
        today = date.today()
        had_birthday = (today.month, today.day) >= (self.dob.month, self.dob.day)
        return today.year - self.dob.year - (0 if had_birthday else 1)


class LabStaff(models.Model):
    """Laboratory staff profile linked one-to-one with User."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="staff_profile",
    )
    designation = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["designation", "user__username"]
        verbose_name_plural = "Lab staff"

    def __str__(self) -> str:
        return f"{self.user.username} — {self.designation}"
