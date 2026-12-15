"""Tests for monthly analytics, package-inclusive top tests, trends, and CSV export."""

from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse

from core.choices import CollectionType, PaymentMode, PaymentStatus
from dashboard.selectors import build_dashboard_summary, list_top_packages, list_top_tests
from payments.models import Payment
from tests.factories import (
    AppointmentFactory,
    AppointmentItemFactory,
    TestFactory,
    TestPackageFactory,
    TimeSlotFactory,
)


@pytest.mark.django_db
def test_package_inclusive_top_tests_monthly_trends_and_csv_export(
    admin_client, staff_client, patient
):
    """Verify package tests roll into top_tests, monthly revenue aggregates, and CSV downloads."""
    target_day = date.today()
    slot = TimeSlotFactory(slot_date=target_day)
    cbc = TestFactory(name="Complete Blood Count")
    pkg = TestPackageFactory(name="Annual Screening", price=Decimal("1200.00"))
    pkg.tests.add(cbc)

    appt = AppointmentFactory(
        patient=patient,
        slot=slot,
        collection_type=CollectionType.HOME_COLLECTION,
        address="12 Hill Road",
        total_amount=Decimal("1200.00"),
    )
    AppointmentItemFactory(appointment=appt, test=None, package=pkg, unit_price=pkg.price)
    Payment.objects.create(
        appointment=appt,
        amount=Decimal("1200.00"),
        mode=PaymentMode.ONLINE_DEMO,
        status=PaymentStatus.PAID,
        idempotency_key="dash-pkg-1",
    )

    top_tests = list_top_tests(limit=10)
    assert any(row.name == "Complete Blood Count" and row.booking_count == 1 for row in top_tests)
    top_pkgs = list_top_packages(limit=5)
    assert top_pkgs[0].name == "Annual Screening"

    summary = build_dashboard_summary(target_day)
    assert summary.monthly_bookings >= 1
    assert summary.monthly_revenue == Decimal("1200.00")
    assert len(summary.daily_trend) == 14
    assert len(summary.monthly_trend) == 6

    dash_resp = admin_client.get(
        reverse("dashboard:index"),
        {"date": target_day.isoformat(), "month": target_day.strftime("%Y-%m")},
    )
    assert dash_resp.status_code == 200
    assert b"1,200.00 INR" in dash_resp.content

    export_url = reverse("dashboard:revenue_export")
    assert staff_client.get(export_url).status_code == 403
    csv_resp = admin_client.get(export_url)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp["Content-Type"]
    assert b"Transaction Ref" in csv_resp.content
    assert b"1200.00" in csv_resp.content
