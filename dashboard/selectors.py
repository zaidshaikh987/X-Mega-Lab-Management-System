"""Read-only analytical queries powering the administrator dashboard."""

from collections import Counter
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from django.db.models import Count, QuerySet, Sum

from accounts.models import LabStaff, Patient
from booking.models import Appointment, AppointmentItem
from core.choices import AppointmentStatus, PaymentStatus
from core.utils import format_currency
from dashboard.analytics import (
    ChannelBreakdown,
    TrendPoint,
    build_collection_mix,
    build_daily_booking_trend,
    build_monthly_trend,
    build_revenue_by_mode,
    get_monthly_bookings_and_revenue,
)
from feedback.models import Feedback
from payments.models import Payment


@dataclass(frozen=True)
class TopTestStat:
    """Ranked test or package booking summary row."""

    name: str
    booking_count: int


@dataclass(frozen=True)
class DashboardSummary:
    """Typed aggregate metrics rendered on the admin dashboard."""

    target_date: date
    daily_bookings: int
    monthly_label: str
    monthly_bookings: int
    monthly_revenue: Decimal
    formatted_monthly_revenue: str
    paid_revenue: Decimal
    formatted_revenue: str
    formatted_pending_revenue: str
    formatted_refunded_revenue: str
    top_tests: list[TopTestStat]
    top_packages: list[TopTestStat]
    daily_trend: list[TrendPoint]
    monthly_trend: list[TrendPoint]
    revenue_by_mode: list[ChannelBreakdown]
    collection_mix: list[ChannelBreakdown]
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


def _sum_payment_status(status: str) -> Decimal:
    """Return sum of payments in a given status cleanly."""
    total = Payment.objects.filter(status=status).aggregate(total=Sum("amount"))["total"]
    return total or Decimal("0.00")


def list_top_tests(limit: int = 10) -> list[TopTestStat]:
    """Return top booked tests including direct tests and tests inside booked packages."""
    counts: Counter[str] = Counter()
    active_items = (
        AppointmentItem.objects.select_related("test", "package")
        .prefetch_related("package__tests")
        .exclude(appointment__status=AppointmentStatus.CANCELLED)
    )

    for item in active_items:
        if item.test_id is not None:
            counts[item.test.name] += 1
        elif item.package_id is not None:
            for pkg_test in item.package.tests.all():
                counts[pkg_test.name] += 1

    ordered = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:limit]
    return [TopTestStat(name=name, booking_count=count) for name, count in ordered]


def list_top_packages(limit: int = 5) -> list[TopTestStat]:
    """Return top booked health packages ordered descending by count."""
    rows = (
        AppointmentItem.objects.filter(package__isnull=False)
        .exclude(appointment__status=AppointmentStatus.CANCELLED)
        .values("package__name")
        .annotate(booking_count=Count("id"))
        .order_by("-booking_count", "package__name")[:limit]
    )
    return [
        TopTestStat(name=row["package__name"], booking_count=row["booking_count"]) for row in rows
    ]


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
    qs = Payment.objects.select_related(
        "appointment__patient__user",
        "appointment__slot",
    ).order_by("-created_at", "-id")
    if status:
        qs = qs.filter(status=status)
    if mode:
        qs = qs.filter(mode=mode)
    return qs


def build_dashboard_summary(
    target_date: date,
    rating: int | None = None,
    month_year: tuple[int, int] | None = None,
) -> DashboardSummary:
    """Assemble typed daily/monthly dashboard KPI metrics and trend charts."""
    yr, mo = month_year or (target_date.year, target_date.month)
    monthly_bookings, monthly_revenue = get_monthly_bookings_and_revenue(yr, mo)
    revenue = get_paid_revenue_total()
    pending = _sum_payment_status(PaymentStatus.PENDING)
    refunded = _sum_payment_status(PaymentStatus.REFUNDED)
    return DashboardSummary(
        target_date=target_date,
        daily_bookings=get_daily_bookings_count(target_date),
        monthly_label=date(yr, mo, 1).strftime("%b %Y"),
        monthly_bookings=monthly_bookings,
        monthly_revenue=monthly_revenue,
        formatted_monthly_revenue=format_currency(monthly_revenue),
        paid_revenue=revenue,
        formatted_revenue=format_currency(revenue),
        formatted_pending_revenue=format_currency(pending),
        formatted_refunded_revenue=format_currency(refunded),
        top_tests=list_top_tests(limit=10),
        top_packages=list_top_packages(limit=5),
        daily_trend=build_daily_booking_trend(target_date),
        monthly_trend=build_monthly_trend(yr, mo),
        revenue_by_mode=build_revenue_by_mode(),
        collection_mix=build_collection_mix(),
        feedback_items=list_feedback(rating=rating),
    )
