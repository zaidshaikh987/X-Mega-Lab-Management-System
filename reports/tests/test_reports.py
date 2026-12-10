"""Tests covering T-3.5 Reports upload, validation, replacement, and download permissions."""

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from core.choices import AppointmentStatus
from core.exceptions import ReportNotAllowed
from reports.models import Report
from reports.services import upload_report
from reports.validators import validate_report_extension, validate_report_size
from tests.factories import AppointmentFactory, PatientFactory


@pytest.mark.django_db
@pytest.mark.parametrize(
    "status",
    [
        AppointmentStatus.BOOKED,
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.SAMPLE_COLLECTED,
        AppointmentStatus.REPORT_READY,
        AppointmentStatus.COMPLETED,
        AppointmentStatus.CANCELLED,
    ],
)
def test_upload_blocked_unless_processing(settings, tmp_path, staff, patient, future_slot, status):
    """T-3.5.1: Reject report upload when appointment is not in PROCESSING."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(patient=patient, slot=future_slot, status=status)
    pdf = SimpleUploadedFile("report.pdf", b"%PDF-1.4 sample", content_type="application/pdf")
    with pytest.raises(ReportNotAllowed):
        upload_report(appt, pdf, staff.user)
    assert Report.objects.count() == 0


@pytest.mark.django_db
def test_upload_sets_report_ready_and_uploaded_by(settings, tmp_path, staff, patient, future_slot):
    """T-3.5.2: Uploading during PROCESSING creates Report and sets REPORT_READY."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.PROCESSING
    )
    pdf = SimpleUploadedFile("cbc.pdf", b"%PDF-1.4 content", content_type="application/pdf")
    report = upload_report(appt, pdf, staff.user)
    appt.refresh_from_db()
    assert appt.status == AppointmentStatus.REPORT_READY
    assert report.uploaded_by == staff.user
    assert str(appt.pk) in str(report)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("filename", "payload", "content_type", "should_pass"),
    [
        ("report.pdf", b"%PDF-1.4 ok", "application/pdf", True),
        ("scan.png", b"\x89PNG\r\n\x1a\nok", "image/png", True),
        ("scan.jpg", b"\xff\xd8\xff\xe0ok", "image/jpeg", True),
        ("malware.exe", b"MZbinary", "application/octet-stream", False),
        ("spoof.pdf", b"MZbinary", "application/pdf", False),
    ],
)
def test_report_file_extension_and_mime_validators(
    settings, tmp_path, staff, patient, future_slot, filename, payload, content_type, should_pass
):
    """T-3.5.3: Accept pdf/png/jpg and reject .exe or spoofed executables."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.PROCESSING
    )
    uploaded = SimpleUploadedFile(filename, payload, content_type=content_type)
    if should_pass:
        report = upload_report(appt, uploaded, staff.user)
        assert report.pk is not None
    else:
        with pytest.raises(ReportNotAllowed):
            upload_report(appt, uploaded, staff.user)


def test_oversize_and_extension_validators_reject_invalid_files():
    """T-3.5.3: Reject files larger than 10 MB or disallowed extensions."""
    oversize = SimpleUploadedFile("big.pdf", b"x" * (10 * 1024 * 1024 + 1))
    with pytest.raises(ValidationError):
        validate_report_size(oversize)

    bad_ext = SimpleUploadedFile("script.exe", b"MZ")
    with pytest.raises(ValidationError):
        validate_report_extension(bad_ext)


@pytest.mark.django_db
def test_report_download_permissions_and_replace_single_row(
    settings, tmp_path, client, patient_client, staff_client, patient, staff, future_slot
):
    """T-3.5.4 & T-3.5.5: Download enforces auth/ownership and replacement keeps one Report row."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.PROCESSING
    )
    upload_url = reverse("reports:upload", kwargs={"appointment_pk": appt.pk})
    assert patient_client.get(upload_url).status_code == 403

    assert staff_client.get(upload_url).status_code == 200
    first_pdf = SimpleUploadedFile("first.pdf", b"%PDF-1.4 v1", content_type="application/pdf")
    resp1 = staff_client.post(upload_url, {"file": first_pdf})
    assert resp1.status_code == 302
    assert Report.objects.filter(appointment=appt).count() == 1

    # Replace report keeps exactly one row
    second_pdf = SimpleUploadedFile("second.pdf", b"%PDF-1.4 v2", content_type="application/pdf")
    resp2 = staff_client.post(upload_url, {"file": second_pdf})
    assert resp2.status_code == 302
    assert Report.objects.filter(appointment=appt).count() == 1

    report = Report.objects.get(appointment=appt)
    download_url = reverse("reports:download", kwargs={"pk": report.pk})
    assert client.get(download_url).status_code == 302
    owner_resp = patient_client.get(download_url)
    assert owner_resp.status_code == 200
    assert b"".join(owner_resp.streaming_content) == b"%PDF-1.4 v2"
    staff_resp = staff_client.get(download_url)
    assert staff_resp.status_code == 200
    b"".join(staff_resp.streaming_content)

    other = PatientFactory()
    client.force_login(other.user)
    assert client.get(download_url).status_code == 403


@pytest.mark.django_db
def test_report_validator_and_permission_edge_cases(
    settings, tmp_path, patient, staff, future_slot
):
    """Reject empty files, bad MIME types, and unauthorized upload callers."""
    from django.contrib.auth.models import AnonymousUser
    from django.core.exceptions import PermissionDenied

    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.PROCESSING
    )
    empty = SimpleUploadedFile("empty.pdf", b"", content_type="application/pdf")
    with pytest.raises(ValidationError):
        validate_report_size(empty)

    bad_mime = SimpleUploadedFile("weird.pdf", b"%PDF-1.4", content_type="text/html")
    with pytest.raises(ReportNotAllowed):
        upload_report(appt, bad_mime, staff.user)

    with pytest.raises(PermissionDenied):
        upload_report(appt, bad_mime, AnonymousUser())
    with pytest.raises(PermissionDenied):
        upload_report(appt, bad_mime, patient.user)


@pytest.mark.django_db
def test_report_inline_view_vs_attachment_download(
    settings, tmp_path, patient_client, patient, staff, future_slot
):
    """SRS 2.1: Support both inline browser report viewing and attachment download."""
    settings.MEDIA_ROOT = tmp_path
    appt = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.PROCESSING
    )
    pdf = SimpleUploadedFile("viewme.pdf", b"%PDF-1.4 inline", content_type="application/pdf")
    report = upload_report(appt, pdf, staff.user)

    dl_url = reverse("reports:download", kwargs={"pk": report.pk})
    attach_resp = patient_client.get(dl_url)
    assert attach_resp.status_code == 200
    assert attach_resp["Content-Disposition"].startswith("attachment;")
    b"".join(attach_resp.streaming_content)

    inline_resp = patient_client.get(dl_url, {"inline": "1"})
    assert inline_resp.status_code == 200
    assert inline_resp["Content-Disposition"].startswith("inline;")
    assert inline_resp["Content-Type"] == "application/pdf"
    b"".join(inline_resp.streaming_content)
