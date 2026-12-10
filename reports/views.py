"""Thin HTTP views for uploading and securely streaming lab reports."""

import mimetypes
from pathlib import Path

from django.contrib import messages
from django.http import FileResponse
from django.shortcuts import redirect
from django.views import View
from django.views.generic import FormView

from booking.selectors import get_appointment_by_pk_or_404
from core.choices import Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from reports.forms import ReportUploadForm
from reports.services import get_report_for_download, upload_report


class ReportUploadView(RoleRequiredMixin, FormView):
    """Allow lab staff or admins to upload or replace an appointment report."""

    required_roles = (Role.STAFF, Role.ADMIN)
    template_name = "reports/upload.html"
    form_class = ReportUploadForm

    def dispatch(self, request, *args, **kwargs):
        """Load target appointment once authorized."""
        if request.user.is_authenticated and (
            request.user.is_superuser or getattr(request.user, "role", None) in self.required_roles
        ):
            self.appointment = get_appointment_by_pk_or_404(self.kwargs["appointment_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Include appointment summary and existing report info if present."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        context["existing_report"] = getattr(self.appointment, "report", None)
        return context

    def form_valid(self, form):
        """Save report atomically and transition appointment to REPORT_READY."""
        try:
            upload_report(self.appointment, form.cleaned_data["file"], self.request.user)
            messages.success(self.request, "Report uploaded and marked ready for patient.")
            return redirect("staff:queue")
        except AppError as exc:
            form.add_error("file", str(exc))
            return self.form_invalid(form)


class ReportDownloadView(RoleRequiredMixin, View):
    """Stream a report file directly or inline via FileResponse after ownership check."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)

    def get(self, request, pk: int):
        """Authorize requester and stream stored report inline or as download."""
        report = get_report_for_download(pk, request.user)
        filename = Path(report.file.name).name
        inline = request.GET.get("inline") == "1"
        content_type, _ = mimetypes.guess_type(filename)
        return FileResponse(
            report.file.open("rb"),
            as_attachment=not inline,
            filename=filename,
            content_type=content_type or "application/octet-stream",
        )
