"""Form for uploading diagnostic test reports."""

from django import forms

from core.forms import AccessibleFormMixin
from reports.validators import validate_report_file


class ReportUploadForm(AccessibleFormMixin, forms.Form):
    """Upload form validating PDF, PNG, or JPG files up to 10 MB."""

    file = forms.FileField(
        label="Diagnostic report file",
        validators=[validate_report_file],
        help_text="Upload a signed PDF, PNG, or JPG file (max 10 MB).",
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg"}),
    )
