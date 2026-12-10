"""Tests covering T-3.7 Admin Dashboard metrics, patient deactivation, and feedback filter."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.urls import reverse

from accounts.models import LabStaff, User
from core.choices import AppointmentStatus, PaymentMode, PaymentStatus, Role
from dashboard.selectors import (
    get_daily_bookings_count,
    get_paid_revenue_total,
    list_feedback,
    list_top_tests,
)
from feedback.models import Feedback
from payments.models import Payment
from tests.factories import (
    AppointmentFactory,
    AppointmentItemFactory,
    TestFactory,
    TimeSlotFactory,
)


@pytest.mark.django_db
def test_dashboard_role_access_and_daily_bookings(
    client, patient_client, staff_client, admin_client, patient
):
    """T-3.7.1 & T-3.7.2: Only ADMIN reaches /dashboard/ and daily counts exclude cancelled."""
    url = reverse("dashboard:index")
    assert client.get(url).status_code == 302
    assert patient_client.get(url).status_code == 403
    assert staff_client.get(url).status_code == 403

    target_day = date.today() + timedelta(days=1)
    slot = TimeSlotFactory(slot_date=target_day, start_time=time(9, 0), end_time=time(9, 30))
    AppointmentFactory(patient=patient, slot=slot, status=AppointmentStatus.BOOKED)
    AppointmentFactory(patient=patient, slot=slot, status=AppointmentStatus.CONFIRMED)
    AppointmentFactory(patient=patient, slot=slot, status=AppointmentStatus.CANCELLED)

    assert get_daily_bookings_count(target_day) == 2
    resp = admin_client.get(url, {"date": target_day.isoformat()})
    assert resp.status_code == 200
    assert resp.context["daily_bookings"] == 2


@pytest.mark.django_db
def test_top_tests_ordered_desc_and_capped_at_ten(patient, future_slot):
    """T-3.7.3: Top tests report orders by count descending and caps at 10."""
    appt = AppointmentFactory(patient=patient, slot=future_slot)
    tests = [TestFactory(name=f"Assay {idx:02d}") for idx in range(12)]
    for idx, item in enumerate(tests):
        for _ in range(idx + 1):
            AppointmentItemFactory(appointment=appt, test=item, unit_price=item.price)

    top = list_top_tests(limit=10)
    assert len(top) == 10
    assert top[0].name == "Assay 11"
    assert top[0].booking_count == 12
    assert top[-1].name == "Assay 02"
    assert top[-1].booking_count == 3


@pytest.mark.django_db
def test_revenue_sums_only_paid_payments(patient, future_slot):
    """T-3.7.4: Revenue summary counts only PAID payments and ignores PENDING/REFUNDED."""
    a1 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("500.00"))
    a2 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("300.00"))
    a3 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("200.00"))

    Payment.objects.create(
        appointment=a1,
        amount=Decimal("500.00"),
        mode=PaymentMode.ONLINE_DEMO,
        status=PaymentStatus.PAID,
        idempotency_key="rev-1",
    )
    Payment.objects.create(
        appointment=a2,
        amount=Decimal("300.00"),
        mode=PaymentMode.PAY_AT_LAB,
        status=PaymentStatus.PENDING,
        idempotency_key="rev-2",
    )
    Payment.objects.create(
        appointment=a3,
        amount=Decimal("200.00"),
        mode=PaymentMode.ONLINE_DEMO,
        status=PaymentStatus.REFUNDED,
        idempotency_key="rev-3",
    )
    assert get_paid_revenue_total() == Decimal("500.00")


@pytest.mark.django_db
def test_admin_can_deactivate_patient_and_blocks_login(client, admin_client, patient):
    """T-3.7.5: Admin toggles patient active flag; deactivated patient cannot log in."""
    patients_url = reverse("dashboard:patients")
    toggle_url = reverse("dashboard:toggle_patient_active", kwargs={"pk": patient.pk})
    assert admin_client.get(patients_url).status_code == 200
    assert admin_client.post(toggle_url).status_code == 302

    patient.user.refresh_from_db()
    assert not patient.user.is_active

    login_resp = client.post(
        reverse("accounts:login"),
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert login_resp.status_code == 200
    assert b"deactivated" in login_resp.content


@pytest.mark.django_db
def test_dashboard_feedback_list_and_rating_filter(admin_client, patient, future_slot):
    """T-3.7.6: Dashboard feedback list displays comments and filters by rating."""
    a1 = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.REPORT_READY
    )
    a2 = AppointmentFactory(patient=patient, slot=future_slot, status=AppointmentStatus.COMPLETED)
    Feedback.objects.create(appointment=a1, rating=5, comments="Clean front desk.")
    Feedback.objects.create(appointment=a2, rating=2, comments="Long wait.")

    assert len(list_feedback()) == 2
    assert len(list_feedback(rating=5)) == 1

    resp = admin_client.get(reverse("dashboard:index"), {"rating": "5"})
    assert resp.status_code == 200
    assert b"Clean front desk." in resp.content
    assert b"Long wait." not in resp.content


@pytest.mark.django_db
def test_admin_can_create_and_toggle_lab_staff_accounts(client, admin_client, staff_client):
    """SRS 2.3/3.7: Admin creates LabStaff in UI and toggles active status cleanly."""
    staff_url = reverse("dashboard:staff")
    create_url = reverse("dashboard:staff_create")
    assert staff_client.get(staff_url).status_code == 403
    assert admin_client.get(staff_url).status_code == 200
    assert admin_client.get(create_url).status_code == 200

    resp = admin_client.post(
        create_url,
        {
            "email": "tester.new@citylab.test",
            "mobile": "9876500112",
            "designation": "Microbiology Analyst",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert resp.status_code == 302
    assert resp["Location"] == staff_url
    created_staff = LabStaff.objects.select_related("user").get(
        user__email="tester.new@citylab.test"
    )
    assert created_staff.user.role == Role.STAFF
    assert created_staff.designation == "Microbiology Analyst"

    # Duplicate staff email rejected cleanly
    dup = admin_client.post(
        create_url,
        {
            "email": "tester.new@citylab.test",
            "mobile": "9876500199",
            "designation": "Analyst",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert dup.status_code == 200
    assert "email" in dup.context["form"].errors

    # New staff can sign in and lands on Staff Console
    login_resp = client.post(
        reverse("accounts:login"),
        {"username": "tester.new@citylab.test", "password": "CorrectHorse9Battery"},
    )
    assert login_resp.status_code == 302
    assert login_resp["Location"] == reverse("staff:queue")
    client.logout()

    # Deactivate and block login
    toggle_url = reverse("dashboard:toggle_staff_active", kwargs={"pk": created_staff.pk})
    assert admin_client.post(toggle_url).status_code == 302
    created_staff.user.refresh_from_db()
    assert not created_staff.user.is_active
    blocked = client.post(
        reverse("accounts:login"),
        {"username": "tester.new@citylab.test", "password": "CorrectHorse9Battery"},
    )
    assert blocked.status_code == 200
    assert b"deactivated" in blocked.content


@pytest.mark.django_db
def test_admin_payment_records_view_filters_and_desk_settlement(
    admin_client, staff_client, patient, future_slot
):
    """SRS 2.3: Admin views/filters payment records and settles pending pay-at-lab."""
    a1 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("400.00"))
    a2 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("700.00"))
    Payment.objects.create(
        appointment=a1,
        amount=Decimal("400.00"),
        mode=PaymentMode.PAY_AT_LAB,
        status=PaymentStatus.PENDING,
        idempotency_key="dash-pay-1",
    )
    Payment.objects.create(
        appointment=a2,
        amount=Decimal("700.00"),
        mode=PaymentMode.ONLINE_DEMO,
        status=PaymentStatus.PAID,
        idempotency_key="dash-pay-2",
    )

    pay_url = reverse("dashboard:payments")
    assert staff_client.get(pay_url).status_code == 403
    filtered = admin_client.get(
        pay_url, {"status": PaymentStatus.PENDING, "mode": PaymentMode.PAY_AT_LAB}
    )
    assert filtered.status_code == 200
    assert len(filtered.context["payments"]) == 1
    assert b"400.00 INR" in filtered.content
    assert b"700.00 INR" not in filtered.content

    settle = admin_client.post(
        reverse("staff:settle_payment", kwargs={"pk": a1.pk}),
        HTTP_REFERER=f"{pay_url}?status=PENDING",
    )
    assert settle.status_code == 302
    assert settle["Location"] == f"{pay_url}?status=PENDING"
    assert User.objects.filter(pk=patient.user_id).exists()
