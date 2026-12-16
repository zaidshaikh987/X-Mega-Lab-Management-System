"""Tests for structured lab test results, reference ranges, and generated PDF reports."""

import pytest
from django.urls import reverse

from core.choices import AppointmentStatus
from core.exceptions import ReportNotAllowed
from reports.models import Report, ReportParameter
from reports.services import ParameterEntry, save_structured_report, upload_report
from tests.factories import AppointmentFactory, PatientFactory


@pytest.mark.django_db
def test_structured_results_auto_generate_pdf_and_store_parameters(
    settings, tmp_path, client, patient_client, staff_client, patient, staff, future_slot
):
    """Staff can publish structured results + reference ranges producing a downloadable PDF."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        status=AppointmentStatus.PROCESSING,
    )
    upload_url = reverse("reports:upload", kwargs={"appointment_pk": appt.pk})
    post_data = {
        "params-TOTAL_FORMS": "2",
        "params-INITIAL_FORMS": "0",
        "params-MIN_NUM_FORMS": "0",
        "params-MAX_NUM_FORMS": "1000",
        "params-0-test_name": "Complete Blood Count",
        "params-0-parameter_name": "Hemoglobin",
        "params-0-observed_value": "13.8",
        "params-0-unit": "g/dL",
        "params-0-reference_range": "12.0 - 15.5",
        "params-1-test_name": "",
        "params-1-parameter_name": "",
        "params-1-observed_value": "",
        "params-1-unit": "",
        "params-1-reference_range": "",
    }
    resp = staff_client.post(upload_url, post_data)
    assert resp.status_code == 302

    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.REPORT_READY
    report = Report.objects.get(appointment=appt)
    assert ReportParameter.objects.filter(report=report).count() == 1

    # Stored PDF starts with %PDF-
    with report.file.open("rb") as handle:
        assert handle.read(5) == b"%PDF-"

    # Dynamic structured PDF endpoint enforces RBAC and streams %PDF-
    struct_url = reverse("reports:structured_pdf", kwargs={"pk": report.pk})
    assert client.get(struct_url).status_code == 302
    ok_pdf = patient_client.get(struct_url)
    assert ok_pdf.status_code == 200
    assert b"%PDF-" in b"".join(ok_pdf.streaming_content)[:20]

    other = PatientFactory()
    client.force_login(other.user)
    assert client.get(struct_url).status_code == 403

    # Detail page renders structured parameters cleanly
    detail_resp = patient_client.get(reverse("booking:detail", kwargs={"pk": appt.pk}))
    assert b"Hemoglobin" in detail_resp.content
    assert b"13.8 g/dL" in detail_resp.content

    # GET upload edit loads pre-existing parameters
    assert staff_client.get(upload_url).status_code == 200


@pytest.mark.django_db
def test_empty_structured_report_and_partial_rows_rejected(
    staff_client, patient, staff, future_slot
):
    """Reject empty upload with no parameters and incomplete parameter rows."""
    appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        status=AppointmentStatus.PROCESSING,
    )
    with pytest.raises(ReportNotAllowed):
        upload_report(appt, None, staff.user)
    with pytest.raises(ReportNotAllowed):
        save_structured_report(appt, None, [], staff.user)

    upload_url = reverse("reports:upload", kwargs={"appointment_pk": appt.pk})
    partial_resp = staff_client.post(
        upload_url,
        {
            "params-TOTAL_FORMS": "1",
            "params-INITIAL_FORMS": "0",
            "params-MIN_NUM_FORMS": "0",
            "params-MAX_NUM_FORMS": "1000",
            "params-0-test_name": "HbA1c",
            "params-0-parameter_name": "",
            "params-0-observed_value": "",
            "params-0-unit": "%",
            "params-0-reference_range": "",
        },
    )
    assert partial_resp.status_code == 200
    assert partial_resp.context["param_formset"].errors

    empty_resp = staff_client.post(
        upload_url,
        {
            "params-TOTAL_FORMS": "1",
            "params-INITIAL_FORMS": "0",
            "params-MIN_NUM_FORMS": "0",
            "params-MAX_NUM_FORMS": "1000",
            "params-0-test_name": "",
            "params-0-parameter_name": "",
            "params-0-observed_value": "",
            "params-0-unit": "",
            "params-0-reference_range": "",
        },
    )
    assert empty_resp.status_code == 200
    assert "file" in empty_resp.context["form"].errors

    created = save_structured_report(
        appt,
        None,
        [ParameterEntry("CBC", "WBC", "6800", "/mcL", "4000 - 11000")],
        staff.user,
    )
    assert created.parameters.count() == 1


@pytest.mark.django_db
def test_dynamic_formset_handles_more_than_four_rows_and_booked_prefill(
    settings, tmp_path, staff_client, patient, future_slot, sample_test
):
    """Upload view supplies expanded booked test names and saves >4 dynamic parameter rows."""
    from tests.factories import AppointmentItemFactory, TestPackageFactory

    settings.MEDIA_ROOT = tmp_path
    pkg = TestPackageFactory(name="Wellness Bundle")
    pkg.tests.add(sample_test)
    appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        status=AppointmentStatus.PROCESSING,
    )
    AppointmentItemFactory(appointment=appt, test=sample_test, unit_price=sample_test.price)
    AppointmentItemFactory(appointment=appt, test=None, package=pkg, unit_price=pkg.price)

    upload_url = reverse("reports:upload", kwargs={"appointment_pk": appt.pk})
    get_resp = staff_client.get(upload_url)
    assert get_resp.status_code == 200
    assert get_resp.context["booked_test_names"] == [sample_test.name]

    post_data = {
        "params-TOTAL_FORMS": "6",
        "params-INITIAL_FORMS": "0",
        "params-MIN_NUM_FORMS": "0",
        "params-MAX_NUM_FORMS": "1000",
    }
    for idx in range(5):
        post_data[f"params-{idx}-test_name"] = f"Panel Test {idx + 1}"
        post_data[f"params-{idx}-parameter_name"] = f"Marker {idx + 1}"
        post_data[f"params-{idx}-observed_value"] = f"{10 + idx}"
        post_data[f"params-{idx}-unit"] = "mg/dL"
        post_data[f"params-{idx}-reference_range"] = "5 - 20"
    # Row index 5 left blank simulating a removed/cleared extra row
    post_data.update(
        {
            "params-5-test_name": "",
            "params-5-parameter_name": "",
            "params-5-observed_value": "",
            "params-5-unit": "",
            "params-5-reference_range": "",
        }
    )
    resp = staff_client.post(upload_url, post_data)
    assert resp.status_code == 302
    assert ReportParameter.objects.filter(report__appointment=appt).count() == 5
