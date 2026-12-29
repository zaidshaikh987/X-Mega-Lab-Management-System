"""Monthly analytics, booking trend series, and CSV export helpers for admin dashboard."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from io import StringIO

from django.db.models import Count, Q, Sum
from django.utils import timezone

from booking.models import Appointment
from core.choices import AppointmentStatus, CollectionType, PaymentMode, PaymentStatus
from core.utils import format_currency
from payments.models import Payment


@dataclass(frozen=True)
class TrendPoint:
    """Single day or month booking & revenue point with precomputed bar percentage."""

    label: str
    bookings: int
    revenue: Decimal
    formatted_revenue: str
    bar_pct: int


@dataclass(frozen=True)
class ChannelBreakdown:
    """Formatted breakdown item for payment modes or collection types."""

    label: str
    count: int
    formatted_amount: str


def _shift_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Shift (year, month) by delta calendar months cleanly."""
    idx = (year * 12 + (month - 1)) + delta
    return idx // 12, (idx % 12) + 1


def _effective_payment_day(payment: Payment) -> date:
    """Resolve accounting date for a payment preferring paid_at then slot_date."""
    if payment.paid_at is not None:
        return payment.paid_at.date()
    return payment.appointment.slot.slot_date


def build_daily_booking_trend(anchor_date: date) -> list[TrendPoint]:
    """Compute a 14-day booking and revenue trend centered around anchor_date."""
    start_day = anchor_date - timedelta(days=6)
    end_day = anchor_date + timedelta(days=7)
    day_counts: dict[date, int] = defaultdict(int)
    day_rev: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))

    appts = (
        Appointment.objects.select_related("slot", "payment")
        .filter(slot__slot_date__gte=start_day, slot__slot_date__lte=end_day)
        .exclude(status=AppointmentStatus.CANCELLED)
    )
    for appt in appts:
        day_counts[appt.slot.slot_date] += 1
        payment = getattr(appt, "payment", None)
        if payment is not None and payment.status == PaymentStatus.PAID:
            day_rev[appt.slot.slot_date] += payment.amount

    max_count = max([day_counts[start_day + timedelta(days=i)] for i in range(14)] + [1])
    points: list[TrendPoint] = []
    for offset in range(14):
        day = start_day + timedelta(days=offset)
        count = day_counts[day]
        rev = day_rev[day]
        pct = int((count / max_count) * 100) if count else 4
        points.append(
            TrendPoint(
                label=day.strftime("%d %b"),
                bookings=count,
                revenue=rev,
                formatted_revenue=format_currency(rev),
                bar_pct=max(4, pct),
            )
        )
    return points


def build_monthly_trend(anchor_year: int, anchor_month: int, months: int = 6) -> list[TrendPoint]:
    """Aggregate monthly non-cancelled bookings and paid revenue over recent months."""
    month_keys = [_shift_month(anchor_year, anchor_month, -i) for i in range(months - 1, -1, -1)]
    booking_totals: dict[tuple[int, int], int] = defaultdict(int)
    revenue_totals: dict[tuple[int, int], Decimal] = defaultdict(lambda: Decimal("0.00"))

    for appt in Appointment.objects.select_related("slot").exclude(
        status=AppointmentStatus.CANCELLED
    ):
        key = (appt.slot.slot_date.year, appt.slot.slot_date.month)
        if key in month_keys:
            booking_totals[key] += 1

    for pay in Payment.objects.select_related("appointment__slot").filter(
        status=PaymentStatus.PAID
    ):
        pay_day = _effective_payment_day(pay)
        key = (pay_day.year, pay_day.month)
        if key in month_keys:
            revenue_totals[key] += pay.amount

    max_val = max([max(booking_totals[k], 0) for k in month_keys] + [1])
    points: list[TrendPoint] = []
    for yr, mo in month_keys:
        cnt = booking_totals[(yr, mo)]
        rev = revenue_totals[(yr, mo)]
        pct = int((cnt / max_val) * 100) if cnt else 4
        points.append(
            TrendPoint(
                label=date(yr, mo, 1).strftime("%b %Y"),
                bookings=cnt,
                revenue=rev,
                formatted_revenue=format_currency(rev),
                bar_pct=max(4, pct),
            )
        )
    return points


def build_revenue_by_mode() -> list[ChannelBreakdown]:
    """Summarize paid transaction count and revenue across payment modes."""
    rows = {
        row["mode"]: row
        for row in Payment.objects.filter(status=PaymentStatus.PAID)
        .values("mode")
        .annotate(total=Sum("amount"), cnt=Count("id"))
    }
    output: list[ChannelBreakdown] = []
    for code, label in PaymentMode.choices:
        match = rows.get(code)
        total = match["total"] if match else Decimal("0.00")
        cnt = match["cnt"] if match else 0
        output.append(
            ChannelBreakdown(label=label, count=cnt, formatted_amount=format_currency(total))
        )
    return output


def build_collection_mix() -> list[ChannelBreakdown]:
    """Summarize active appointment volume between Lab Visit and Home Collection."""
    rows = {
        row["collection_type"]: row
        for row in Appointment.objects.exclude(status=AppointmentStatus.CANCELLED)
        .values("collection_type")
        .annotate(cnt=Count("id"), total=Sum("total_amount"))
    }
    output: list[ChannelBreakdown] = []
    for code, label in CollectionType.choices:
        match = rows.get(code)
        total = match["total"] if match else Decimal("0.00")
        cnt = match["cnt"] if match else 0
        output.append(
            ChannelBreakdown(label=label, count=cnt, formatted_amount=format_currency(total))
        )
    return output


def get_monthly_bookings_and_revenue(year: int, month: int) -> tuple[int, Decimal]:
    """Return active booking count and paid revenue for the specified year and month."""
    bookings = (
        Appointment.objects.filter(slot__slot_date__year=year, slot__slot_date__month=month)
        .exclude(status=AppointmentStatus.CANCELLED)
        .count()
    )
    tz = timezone.get_current_timezone()
    next_year, next_month = _shift_month(year, month, 1)
    start_dt = datetime(year, month, 1, tzinfo=tz)
    end_dt = datetime(next_year, next_month, 1, tzinfo=tz)
    paid_sum = Payment.objects.filter(status=PaymentStatus.PAID).filter(
        Q(paid_at__gte=start_dt, paid_at__lt=end_dt)
        | Q(
            paid_at__isnull=True,
            appointment__slot__slot_date__gte=date(year, month, 1),
            appointment__slot__slot_date__lt=date(next_year, next_month, 1),
        )
    ).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    return bookings, paid_sum


def export_revenue_csv() -> str:
    """Build CSV export of all payment transactions for administrative reporting."""
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Transaction Ref",
            "Appointment ID",
            "Sample Code",
            "Patient",
            "Slot Date",
            "Mode",
            "Channel",
            "Status",
            "Amount (INR)",
            "Paid At",
        ]
    )
    qs = Payment.objects.select_related("appointment__patient", "appointment__slot").order_by(
        "-created_at", "-id"
    )
    for pay in qs:
        writer.writerow(
            [
                pay.transaction_ref or pay.idempotency_key,
                pay.appointment_id,
                pay.appointment.sample_code,
                pay.appointment.patient.full_name,
                pay.appointment.slot.slot_date.isoformat(),
                pay.get_mode_display(),
                pay.get_gateway_method_display(),
                pay.get_status_display(),
                f"{pay.amount:.2f}",
                pay.paid_at.isoformat() if pay.paid_at else "",
            ]
        )
    return buf.getvalue()
