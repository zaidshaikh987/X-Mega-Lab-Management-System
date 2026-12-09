"""Tests covering T-3.4 Payments, idempotency, refunds, and receipt access."""

from decimal import Decimal

import pytest
from django.urls import reverse

from booking.services import cancel_appointment
from core.choices import PaymentMode, PaymentStatus
from core.exceptions import PaymentMismatch
from payments.models import Payment
from payments.services import PaymentPayload, record_payment
from tests.factories import AppointmentFactory, PatientFactory


@pytest.mark.django_db
def test_online_demo_marks_paid_and_stamps_paid_at(patient, future_slot):
    """T-3.4.1: ONLINE_DEMO payment sets PAID status and timestamps paid_at."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("500.00"))
    payment = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("500.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-online-1",
        )
    )
    assert payment.status == PaymentStatus.PAID
    assert payment.paid_at is not None
    assert str(appt.pk) in str(payment)


@pytest.mark.django_db
def test_pay_at_lab_leaves_pending_status(patient, future_slot):
    """T-3.4.2: PAY_AT_LAB records a PENDING payment without paid_at."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("350.00"))
    payment = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("350.00"),
            mode=PaymentMode.PAY_AT_LAB,
            idempotency_key="key-lab-1",
        )
    )
    assert payment.status == PaymentStatus.PENDING
    assert payment.paid_at is None


@pytest.mark.django_db
def test_payment_amount_mismatch_raises(patient, future_slot):
    """T-3.4.3: Amount unequal to appointment total_amount raises PaymentMismatch."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("600.00"))
    with pytest.raises(PaymentMismatch):
        record_payment(
            PaymentPayload(
                appointment=appt,
                amount=Decimal("599.00"),
                mode=PaymentMode.ONLINE_DEMO,
                idempotency_key="key-mismatch-1",
            )
        )
    assert Payment.objects.count() == 0


@pytest.mark.django_db
def test_replaying_idempotency_key_creates_no_second_payment(patient, future_slot):
    """T-3.4.4: Replaying idempotency_key returns existing payment without duplicating."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("400.00"))
    first = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("400.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-replay-1",
        )
    )
    second = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("400.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-replay-1",
        )
    )
    assert first.pk == second.pk
    assert Payment.objects.filter(appointment=appt).count() == 1


@pytest.mark.django_db
def test_receipt_access_and_checkout_view(
    client, patient_client, staff_client, patient, future_slot
):
    """T-3.4.5: Receipt renders only for owner and staff; 403 for other patient; 302 for anon."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("450.00"))
    checkout_url = reverse("payments:checkout", kwargs={"appointment_pk": appt.pk})
    receipt_url = reverse("payments:receipt", kwargs={"appointment_pk": appt.pk})

    assert patient_client.get(checkout_url).status_code == 200
    resp = patient_client.post(
        checkout_url,
        {"mode": PaymentMode.ONLINE_DEMO, "idempotency_key": "checkout-key-1"},
    )
    assert resp.status_code == 302
    assert resp["Location"] == receipt_url

    assert patient_client.get(receipt_url).status_code == 200
    assert staff_client.get(receipt_url).status_code == 200
    assert client.get(receipt_url).status_code == 302

    other = PatientFactory()
    other_client = client
    other_client.force_login(other.user)
    assert other_client.get(receipt_url).status_code == 403
    assert other_client.get(checkout_url).status_code == 403


@pytest.mark.django_db
def test_cancelling_paid_appointment_refunds_payment(patient, future_slot):
    """T-3.4.6: Cancelling a PAID appointment flips payment status to REFUNDED."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("700.00"))
    payment = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("700.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-refund-1",
        )
    )
    assert payment.status == PaymentStatus.PAID

    cancel_appointment(appt, patient.user)
    payment.refresh_from_db()
    assert payment.status == PaymentStatus.REFUNDED


@pytest.mark.django_db
def test_settle_pay_at_lab_and_cancelled_appointment_payment_blocked(patient, future_slot):
    """Settle pending pay-at-lab payment and reject paying a cancelled appointment."""
    from core.choices import AppointmentStatus
    from core.exceptions import InvalidTransition
    from payments.services import settle_pay_at_lab

    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("300.00"))
    pending = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("300.00"),
            mode=PaymentMode.PAY_AT_LAB,
            idempotency_key="key-settle-1",
        )
    )
    assert pending.status == PaymentStatus.PENDING
    # Upgrading PAY_AT_LAB pending payment to ONLINE_DEMO succeeds
    upgraded = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("300.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-upgrade-1",
        )
    )
    assert upgraded.pk == pending.pk
    assert upgraded.status == PaymentStatus.PAID
    # Replaying PAID appointment returns existing payment without duplicating
    replayed = record_payment(
        PaymentPayload(
            appointment=appt,
            amount=Decimal("300.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="key-upgrade-2",
        )
    )
    assert replayed.pk == pending.pk

    appt_desk = AppointmentFactory(
        patient=patient, slot=future_slot, total_amount=Decimal("200.00")
    )
    record_payment(
        PaymentPayload(
            appointment=appt_desk,
            amount=Decimal("200.00"),
            mode=PaymentMode.PAY_AT_LAB,
            idempotency_key="key-desk-1",
        )
    )
    settled = settle_pay_at_lab(appt_desk)
    assert settled.status == PaymentStatus.PAID
    assert settle_pay_at_lab(appt_desk).pk == settled.pk

    cancelled_appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        status=AppointmentStatus.CANCELLED,
        total_amount=Decimal("300.00"),
    )
    with pytest.raises(InvalidTransition):
        record_payment(
            PaymentPayload(
                appointment=cancelled_appt,
                amount=Decimal("300.00"),
                mode=PaymentMode.ONLINE_DEMO,
                idempotency_key="key-cancelled-1",
            )
        )
