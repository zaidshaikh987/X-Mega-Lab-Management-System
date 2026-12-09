"""T-4 End-to-end workflow test walking the full patient -> staff -> admin lifecycle."""

from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from booking.models import Appointment
from core.choices import AppointmentStatus, PaymentMode, PaymentStatus
from payments.models import Payment
from reports.models import Report
from tests.factories import TestFactory


@pytest.mark.e2e
@pytest.mark.django_db(transaction=True)
def test_full_end_to_end_appointment_lifecycle(settings, tmp_path, staff, admin_user, future_slot):
    """T-4: Walk register -> browse -> book 2 tests -> pay -> process -> upload -> download -> feedback -> dashboard."""
    settings.MEDIA_ROOT = tmp_path
    test_one = TestFactory(name="Lipid Panel", price=Decimal("450.00"))
    test_two = TestFactory(name="Kidney Function", price=Decimal("550.00"))

    patient_client = Client()
    staff_client = Client()
    admin_client = Client()
    staff_client.force_login(staff.user)
    admin_client.force_login(admin_user)

    # 1. Register
    reg_resp = patient_client.post(
        reverse("accounts:register"),
        {
            "full_name": "Kavita Rao",
            "email": "kavita@example.test",
            "mobile": "9845012345",
            "gender": "FEMALE",
            "address": "8 Residency Road",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert reg_resp.status_code == 302

    # 2. Browse catalog
    browse_resp = patient_client.get(reverse("catalog:list"), {"q": "Lipid"})
    assert browse_resp.status_code == 200
    assert b"Lipid Panel" in browse_resp.content

    # 3. Book 2 tests through 3 wizard steps
    assert (
        patient_client.post(
            reverse("booking:step1"),
            {"test_ids": [test_one.pk, test_two.pk], "package_ids": []},
        ).status_code
        == 302
    )
    assert (
        patient_client.post(
            reverse("booking:step2"),
            {
                "slot": future_slot.pk,
                "collection_type": "HOME_COLLECTION",
                "address": "8 Residency Road",
                "notes": "Ring bell once",
            },
        ).status_code
        == 302
    )
    book_resp = patient_client.post(reverse("booking:step3"))
    assert book_resp.status_code == 302
    appt = Appointment.objects.get(patient__user__email="kavita@example.test")
    assert appt.status == AppointmentStatus.BOOKED
    assert appt.total_amount == Decimal("1000.00")

    # 4. Pay online demo
    checkout_url = reverse("payments:checkout", kwargs={"appointment_pk": appt.pk})
    checkout_page = patient_client.get(checkout_url)
    assert checkout_page.status_code == 200
    idem_key = checkout_page.context["form"].initial["idempotency_key"]
    assert (
        patient_client.post(
            checkout_url,
            {"mode": PaymentMode.ONLINE_DEMO, "idempotency_key": idem_key},
        ).status_code
        == 302
    )
    payment = Payment.objects.get(appointment=appt)
    assert payment.status == PaymentStatus.PAID

    # 5. Staff confirm -> collect -> process
    assert staff_client.post(reverse("staff:confirm", kwargs={"pk": appt.pk})).status_code == 302
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.CONFIRMED

    assert (
        staff_client.post(reverse("staff:collect_sample", kwargs={"pk": appt.pk})).status_code
        == 302
    )
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.SAMPLE_COLLECTED

    assert (
        staff_client.post(reverse("staff:start_processing", kwargs={"pk": appt.pk})).status_code
        == 302
    )
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.PROCESSING

    # 6. Staff upload report -> REPORT_READY
    report_pdf = SimpleUploadedFile("kavita.pdf", b"%PDF-1.4 e2e", content_type="application/pdf")
    assert (
        staff_client.post(
            reverse("reports:upload", kwargs={"appointment_pk": appt.pk}),
            {"file": report_pdf},
        ).status_code
        == 302
    )
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.REPORT_READY

    # 7. Patient downloads report
    report = Report.objects.get(appointment=appt)
    dl_resp = patient_client.get(reverse("reports:download", kwargs={"pk": report.pk}))
    assert dl_resp.status_code == 200
    assert b"".join(dl_resp.streaming_content) == b"%PDF-1.4 e2e"
    assert appt.status == AppointmentStatus.REPORT_READY

    # 8. Patient leaves feedback
    assert (
        patient_client.post(
            reverse("feedback:create", kwargs={"appointment_pk": appt.pk}),
            {"rating": 5, "comments": "Very smooth home visit."},
        ).status_code
        == 302
    )

    # 9. Admin sees feedback and revenue in dashboard
    dash_resp = admin_client.get(
        reverse("dashboard:index"),
        {"date": future_slot.slot_date.isoformat()},
    )
    assert dash_resp.status_code == 200
    assert b"Very smooth home visit." in dash_resp.content
    assert b"1,000.00 INR" in dash_resp.content
