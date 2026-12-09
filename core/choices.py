"""Shared domain enumerations used across models, forms, and services."""

from django.db import models


class Role(models.TextChoices):
    """User account role controlling access across the application."""

    PATIENT = "PATIENT", "Patient"
    STAFF = "STAFF", "Lab Staff"
    ADMIN = "ADMIN", "Administrator"


class CollectionType(models.TextChoices):
    """Sample collection modes supported by the laboratory."""

    LAB_VISIT = "LAB_VISIT", "Lab visit"
    HOME_COLLECTION = "HOME_COLLECTION", "Home collection"


class AppointmentStatus(models.TextChoices):
    """Lifecycle states of a laboratory appointment."""

    BOOKED = "BOOKED", "Booked"
    CONFIRMED = "CONFIRMED", "Confirmed"
    SAMPLE_COLLECTED = "SAMPLE_COLLECTED", "Sample collected"
    PROCESSING = "PROCESSING", "Processing"
    REPORT_READY = "REPORT_READY", "Report ready"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class PaymentMode(models.TextChoices):
    """Supported payment modes at checkout."""

    ONLINE_DEMO = "ONLINE_DEMO", "Online payment"
    PAY_AT_LAB = "PAY_AT_LAB", "Pay at lab"


class PaymentStatus(models.TextChoices):
    """Settlement state of an appointment payment."""

    PENDING = "PENDING", "Pending"
    PAID = "PAID", "Paid"
    FAILED = "FAILED", "Failed"
    REFUNDED = "REFUNDED", "Refunded"


class Gender(models.TextChoices):
    """Patient gender options."""

    MALE = "MALE", "Male"
    FEMALE = "FEMALE", "Female"
    OTHER = "OTHER", "Other"
