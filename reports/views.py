"""Thin HTTP views for uploading structured/file reports and downloading PDFs."""

import mimetypes
from io import BytesIO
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
from reports.forms import ReportParameterFormSet, ReportUploadForm
from reports.pdf import ReportPdfInput, generate_lab_report_pdf
from reports.services import ParameterEntry, get_report_for_download, save_structured_report


def _extract_parameters(formset) -> list[ParameterEntry]:
    """Convert non-empty cleaned formset rows into ParameterEntry objects."""
    entries: list[ParameterEntry] = []
    for row in formset.cleaned_data:
        test_name = (row.get("test_name") or "").strip()
        if not test_name:
            continue
        entries.append(
            ParameterEntry(
                test_name=test_name,
                parameter_name=row["parameter_name"].strip(),
                observed_value=row["observed_value"].strip(),
                unit=(row.get("unit") or "").strip(),
                reference_range=row["reference_range"].strip(),
            )
        )
    return entries


class ReportUploadView(RoleRequiredMixin, FormView):
    """Allow lab staff or admins to upload a file and/or enter structured test results."""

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

    def _build_param_formset(self):
        """Build optional parameter formset preserving initial rows on GET."""
        if self.request.method == "POST" and "params-TOTAL_FORMS" in self.request.POST:
            return ReportParameterFormSet(self.request.POST, prefix="params")
        existing_report = getattr(self.appointment, "report", None)
        if existing_report is not None and existing_report.parameters.exists():
            initial = [
                {
                    "test_name": p.test_name,
                    "parameter_name": p.parameter_name,
                    "observed_value": p.observed_value,
                    "unit": p.unit,
                    "reference_range": p.reference_range,
                }
                for p in existing_report.parameters.all()
            ]
            return ReportParameterFormSet(initial=initial, prefix="params")
        return ReportParameterFormSet(prefix="params")

    def _booked_test_names(self) -> list[str]:
        """Collect distinct test names ordered in this appointment for one-click prefill."""
        names: list[str] = []
        seen: set[str] = set()
        for item in self.appointment.items.select_related("test", "package").prefetch_related(
            "package__tests"
        ):
            candidates = (
                [item.test.name]
                if item.test_id
                else [pkg_test.name for pkg_test in item.package.tests.all()]
            )
            for name in candidates:
                if name not in seen:
                    seen.add(name)
                    names.append(name)
        return names

    def get_context_data(self, **kwargs):
        """Include appointment summary, existing report, and parameter formset."""
        context = super().get_context_data(**kwargs)
        context["appointment"] = self.appointment
        context["existing_report"] = getattr(self.appointment, "report", None)
        context["param_formset"] = kwargs.get("param_formset") or self._build_param_formset()
        context["booked_test_names"] = self._booked_test_names()
        return context

    def form_valid(self, form):
        """Save structured results and/or file atomically and mark REPORT_READY."""
        has_formset_post = "params-TOTAL_FORMS" in self.request.POST
        param_formset = self._build_param_formset()
        if has_formset_post and not param_formset.is_valid():
            return self.render_to_response(
                self.get_context_data(form=form, param_formset=param_formset)
            )
        parameters = _extract_parameters(param_formset) if has_formset_post else []
        try:
            save_structured_report(
                self.appointment,
                form.cleaned_data.get("file"),
                parameters,
                self.request.user,
            )
            messages.success(self.request, "Report saved and marked ready for patient.")
            return redirect("staff:queue")
        except AppError as exc:
            form.add_error("file", str(exc))
            return self.render_to_response(
                self.get_context_data(form=form, param_formset=param_formset)
            )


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


class ReportStructuredPdfView(RoleRequiredMixin, View):
    """Render and download structured CityLab PDF report dynamically for any report."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)

    def get(self, request, pk: int):
        """Authorize requester and stream generated structured A4 PDF report."""
        report = get_report_for_download(pk, request.user)
        staff_profile = getattr(report.uploaded_by, "staff_profile", None)
        verified_by = (
            f"{staff_profile.designation} ({report.uploaded_by.email})"
            if staff_profile
            else report.uploaded_by.email
        )
        pdf_bytes = generate_lab_report_pdf(
            ReportPdfInput(
                appointment=report.appointment,
                parameters=list(report.parameters.all()),
                verified_by=verified_by,
            )
        )
        return FileResponse(
            BytesIO(pdf_bytes),
            as_attachment=True,
            filename=f"{report.appointment.sample_code}-report.pdf",
            content_type="application/pdf",
        )
