"""Tests for sandbox payment gateway methods, patient transaction history, and PDF receipts."""

from decimal import Decimal

import pytest
from django.urls import reverse

from core.choices import GatewayMethod, PaymentMode, PaymentStatus
from payments.services import PaymentPayload, record_payment
from tests.factories import AppointmentFactory, PatientFactory


@pytest.mark.django_db
def test_gateway_method_transaction_ref_and_patient_history(
    client, patient_client, staff_client, patient, future_slot
):
    """Verify gateway channel metadata, transaction_ref, history isolation, and PDF receipt."""
    appt = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("650.00"))
    checkout_url = reverse("payments:checkout", kwargs={"appointment_pk": appt.pk})
    resp = patient_client.post(
        checkout_url,
        {
            "mode": PaymentMode.ONLINE_DEMO,
            "gateway_method": GatewayMethod.CARD,
            "gateway_note": "Card ending 4242",
            "idempotency_key": "gw-card-1",
        },
    )
    assert resp.status_code == 302
    appt.refresh_from_db()
    payment = appt.payment
    assert payment.status == PaymentStatus.PAID
    assert payment.gateway_method == GatewayMethod.CARD
    assert payment.transaction_ref.startswith("CLB-TXN-")

    # Other patient gets their own empty history, not patient's row
    history_url = reverse("payments:history")
    own_history = patient_client.get(history_url)
    assert own_history.status_code == 200
    assert payment.transaction_ref.encode() in own_history.content

    other = PatientFactory()
    client.force_login(other.user)
    other_history = client.get(history_url)
    assert other_history.status_code == 200
    assert payment.transaction_ref.encode() not in other_history.content

    # Receipt PDF access
    pdf_url = reverse("payments:receipt_pdf", kwargs={"appointment_pk": appt.pk})
    assert client.get(pdf_url).status_code == 403
    ok_pdf = patient_client.get(pdf_url)
    assert ok_pdf.status_code == 200
    assert b"%PDF-" in b"".join(ok_pdf.streaming_content)[:20]
    assert staff_client.get(pdf_url).status_code == 200

    # Pay-at-lab upgraded to ONLINE_DEMO generates transaction_ref
    appt2 = AppointmentFactory(patient=patient, slot=future_slot, total_amount=Decimal("300.00"))
    record_payment(
        PaymentPayload(
            appointment=appt2,
            amount=Decimal("300.00"),
            mode=PaymentMode.PAY_AT_LAB,
            idempotency_key="gw-lab-1",
        )
    )
    upgraded = record_payment(
        PaymentPayload(
            appointment=appt2,
            amount=Decimal("300.00"),
            mode=PaymentMode.ONLINE_DEMO,
            idempotency_key="gw-lab-2",
            gateway_method=GatewayMethod.NETBANKING,
        )
    )
    assert upgraded.status == PaymentStatus.PAID
    assert upgraded.transaction_ref.startswith("CLB-TXN-")
    assert upgraded.gateway_method == GatewayMethod.NETBANKING
