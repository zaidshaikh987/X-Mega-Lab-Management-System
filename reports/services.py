"""Write and authorized access services for diagnostic report files."""

import logging

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404

from booking.models import Appointment
from booking.services import mark_report_ready
from core.choices import AppointmentStatus, Role
from core.exceptions import ReportNotAllowed
from reports.models import Report
from reports.validators import validate_report_file

logger = logging.getLogger(__name__)


def _assert_staff_uploader(user) -> None:
    """Require authenticated staff or admin privileges for report upload."""
    if not user.is_authenticated:
        raise PermissionDenied("Authentication required.")
    if user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN):
        return
    raise PermissionDenied("Only lab staff may upload reports.")


def _save_or_replace_report(
    locked: Appointment, existing: Report | None, uploaded_file, uploaded_by
) -> Report:
    """Create a report or replace the stored file while preserving one row."""
    if existing is None:
        return Report.objects.create(
            appointment=locked,
            file=uploaded_file,
            uploaded_by=uploaded_by,
        )
    previous_name = existing.file.name
    storage = existing.file.storage
    existing.file = uploaded_file
    existing.uploaded_by = uploaded_by
    existing.save()
    if previous_name and previous_name != existing.file.name:
        transaction.on_commit(lambda: storage.delete(previous_name))
    return existing


def upload_report(appointment: Appointment, uploaded_file, uploaded_by) -> Report:
    """Validate and save a diagnostic report atomically, marking appointment REPORT_READY."""
    _assert_staff_uploader(uploaded_by)
    try:
        validate_report_file(uploaded_file)
    except ValidationError as exc:
        raise ReportNotAllowed(" ".join(exc.messages)) from exc

    with transaction.atomic():
        locked = Appointment.objects.select_for_update().get(pk=appointment.pk)
        existing = Report.objects.filter(appointment=locked).first()
        can_upload = locked.status == AppointmentStatus.PROCESSING or (
            locked.status == AppointmentStatus.REPORT_READY and existing is not None
        )
        if not can_upload:
            raise ReportNotAllowed("A report needs a sample in processing.")

        report = _save_or_replace_report(locked, existing, uploaded_file, uploaded_by)
        if locked.status == AppointmentStatus.PROCESSING:
            mark_report_ready(locked)

        logger.info(
            "Report saved appointment_id=%s report_id=%s user_id=%s",
            locked.pk,
            report.pk,
            uploaded_by.pk,
        )
        return report


def get_report_for_download(pk: int, user) -> Report:
    """Fetch a report enforcing patient ownership or staff/admin access."""
    report = get_object_or_404(
        Report.objects.select_related("appointment__patient__user"),
        pk=pk,
    )
    is_staff = user.is_superuser or getattr(user, "role", None) in (Role.STAFF, Role.ADMIN)
    if is_staff or report.appointment.patient.user_id == user.pk:
        return report
    raise PermissionDenied("You may only download your own lab reports.")
