"""Write and authorized access services for diagnostic report files and parameters."""

import logging
from dataclasses import dataclass

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404

from booking.models import Appointment
from booking.services import mark_report_ready
from core.choices import AppointmentStatus, Role
from core.exceptions import ReportNotAllowed
from reports.models import Report, ReportParameter
from reports.pdf import ReportPdfInput, generate_lab_report_pdf
from reports.validators import validate_report_file

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ParameterEntry:
    """Single validated structured measurement row stored alongside a report."""

    test_name: str
    parameter_name: str
    observed_value: str
    unit: str
    reference_range: str


def _assert_staff_uploader(user) -> None:
    """Require authenticated staff or admin privileges for report upload."""
    if not user.is_authenticated:
        raise PermissionDenied("Authentication required.")
    if user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN):
        return
    raise PermissionDenied("Only lab staff may upload reports.")


def _save_or_replace_report(
    locked: Appointment, existing: Report | None, report_file, uploaded_by
) -> Report:
    """Create a report or replace the stored file while preserving one row."""
    if existing is None:
        return Report.objects.create(
            appointment=locked,
            file=report_file,
            uploaded_by=uploaded_by,
        )
    previous_name = existing.file.name
    storage = existing.file.storage
    existing.file = report_file
    existing.uploaded_by = uploaded_by
    existing.save()
    if previous_name and previous_name != existing.file.name:
        transaction.on_commit(lambda: storage.delete(previous_name))
    return existing


def _sync_report_parameters(report: Report, parameters: list[ParameterEntry]) -> None:
    """Replace structured parameter rows on report cleanly inside atomic block."""
    ReportParameter.objects.filter(report=report).delete()
    if not parameters:
        return
    rows = [
        ReportParameter(
            report=report,
            test_name=entry.test_name.strip(),
            parameter_name=entry.parameter_name.strip(),
            observed_value=entry.observed_value.strip(),
            unit=entry.unit.strip(),
            reference_range=entry.reference_range.strip(),
            sort_order=idx,
        )
        for idx, entry in enumerate(parameters)
    ]
    ReportParameter.objects.bulk_create(rows)


def _staff_verifier_label(user) -> str:
    """Return readable staff designation or email for generated report PDFs."""
    staff_profile = getattr(user, "staff_profile", None)
    if staff_profile is not None:
        return f"{staff_profile.designation} ({user.email})"
    return user.email


def save_structured_report(
    appointment: Appointment,
    uploaded_file,
    parameters: list[ParameterEntry],
    uploaded_by,
) -> Report:
    """Validate and store uploaded file and/or structured PDF report, moving to REPORT_READY."""
    _assert_staff_uploader(uploaded_by)
    if uploaded_file is None and not parameters:
        raise ReportNotAllowed("Upload a report file or enter at least one test parameter.")
    if uploaded_file is not None:
        try:
            validate_report_file(uploaded_file)
        except ValidationError as exc:
            raise ReportNotAllowed(" ".join(exc.messages)) from exc

    with transaction.atomic():
        locked = (
            Appointment.objects.select_for_update()
            .select_related("patient__user", "slot")
            .prefetch_related("items__test", "items__package")
            .get(pk=appointment.pk)
        )
        existing = Report.objects.filter(appointment=locked).first()
        can_upload = locked.status == AppointmentStatus.PROCESSING or (
            locked.status == AppointmentStatus.REPORT_READY and existing is not None
        )
        if not can_upload:
            raise ReportNotAllowed("A report needs a sample in processing.")

        target_file = uploaded_file
        if target_file is None:
            pdf_bytes = generate_lab_report_pdf(
                ReportPdfInput(
                    appointment=locked,
                    parameters=[entry.__dict__ for entry in parameters],
                    verified_by=_staff_verifier_label(uploaded_by),
                )
            )
            target_file = ContentFile(pdf_bytes, name=f"{locked.sample_code}.pdf")

        report = _save_or_replace_report(locked, existing, target_file, uploaded_by)
        if parameters:
            _sync_report_parameters(report, parameters)
        if locked.status == AppointmentStatus.PROCESSING:
            mark_report_ready(locked, actor=uploaded_by)

        logger.info(
            "Report saved appointment_id=%s report_id=%s user_id=%s",
            locked.pk,
            report.pk,
            uploaded_by.pk,
        )
        return report


def upload_report(appointment: Appointment, uploaded_file, uploaded_by) -> Report:
    """Validate and save a diagnostic report file atomically, marking REPORT_READY."""
    if uploaded_file is None:
        raise ReportNotAllowed("Please select a report file to upload.")
    return save_structured_report(appointment, uploaded_file, [], uploaded_by)


def get_report_for_download(pk: int, user) -> Report:
    """Fetch a report enforcing patient ownership or staff/admin access."""
    report = get_object_or_404(
        Report.objects.select_related(
            "appointment__patient__user",
            "appointment__slot",
            "uploaded_by__staff_profile",
        ).prefetch_related("parameters", "appointment__items__test", "appointment__items__package"),
        pk=pk,
    )
    is_staff = user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN)
    if is_staff or report.appointment.patient.user_id == user.pk:
        return report
    raise PermissionDenied("You may only download your own lab reports.")
