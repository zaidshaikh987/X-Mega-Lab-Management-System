"""Read-only analytical queries powering the administrator dashboard."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Count, QuerySet, Sum

from accounts.models import LabStaff, Patient
from booking.models import Appointment, AppointmentItem
from core.choices import AppointmentStatus, PaymentStatus
from core.utils import format_currency
from feedback.models import Feedback
from payments.models import Payment


@dataclass(frozen=True)
class TopTestStat:
    """Ranked test booking summary row."""

    name: str
    booking_count: int


@dataclass(frozen=True)
class DashboardSummary:
    """Typed aggregate metrics rendered on the admin dashboard."""

    target_date: date
    daily_bookings: int
    paid_revenue: Decimal
    formatted_revenue: str
    top_tests: list[TopTestStat]
    feedback_items: QuerySet[Feedback]


def get_daily_bookings_count(target_date: date) -> int:
    """Count non-cancelled appointments scheduled for target_date."""
    return (
        Appointment.objects.filter(slot__slot_date=target_date)
        .exclude(status=AppointmentStatus.CANCELLED)
        .count()
    )


def get_paid_revenue_total() -> Decimal:
    """Sum amounts of PAID payments only, excluding PENDING, FAILED, and REFUNDED."""
    total = Payment.objects.filter(status=PaymentStatus.PAID).aggregate(total=Sum("amount"))[
        "total"
    ]
    return total or Decimal("0.00")


def list_top_tests(limit: int = 10) -> list[TopTestStat]:
    """Return top booked tests ordered descending by count, capped at limit."""
    rows = (
        AppointmentItem.objects.filter(test__isnull=False)
        .exclude(appointment__status=AppointmentStatus.CANCELLED)
        .values("test__name")
        .annotate(booking_count=Count("id"))
        .order_by("-booking_count", "test__name")[:limit]
    )
    return [TopTestStat(name=row["test__name"], booking_count=row["booking_count"]) for row in rows]


def list_feedback(rating: int | None = None) -> QuerySet[Feedback]:
    """Return patient feedback ordered newest first, optionally filtered by rating."""
    qs = Feedback.objects.select_related("appointment__patient__user")
    if rating is not None:
        qs = qs.filter(rating=rating)
    return qs


def list_patients_for_admin() -> QuerySet[Patient]:
    """Return all registered patients with user status preloaded."""
    return Patient.objects.select_related("user").order_by("full_name")


def list_staff_for_admin() -> QuerySet[LabStaff]:
    """Return all laboratory staff profiles with linked user accounts."""
    return LabStaff.objects.select_related("user").order_by("designation", "user__email")


def list_payments_for_admin(status: str = "", mode: str = "") -> QuerySet[Payment]:
    """Return payment records ordered newest first with optional status and mode filters."""
    qs = Payment.objects.select_related("appointment__patient__user").order_by("-created_at", "-id")
    if status:
        qs = qs.filter(status=status)
    if mode:
        qs = qs.filter(mode=mode)
    return qs


def build_dashboard_summary(target_date: date, rating: int | None = None) -> DashboardSummary:
    """Assemble typed dashboard KPI metrics and filtered feedback."""
    revenue = get_paid_revenue_total()
    return DashboardSummary(
        target_date=target_date,
        daily_bookings=get_daily_bookings_count(target_date),
        paid_revenue=revenue,
        formatted_revenue=format_currency(revenue),
        top_tests=list_top_tests(limit=10),
        feedback_items=list_feedback(rating=rating),
    )
