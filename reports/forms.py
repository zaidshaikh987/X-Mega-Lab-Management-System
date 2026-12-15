"""Forms for uploading diagnostic test files and entering structured parameters."""

from django import forms

from core.forms import AccessibleFormMixin
from reports.validators import validate_report_file


class ReportUploadForm(AccessibleFormMixin, forms.Form):
    """Optional report file upload validated for PDF, PNG, or JPG up to 10 MB."""

    file = forms.FileField(
        required=False,
        label="Signed diagnostic report file (optional if entering results below)",
        validators=[validate_report_file],
        help_text=(
            "Upload a PDF, PNG, or JPG scan (max 10 MB), "
            "or enter test values below to auto-generate a PDF."
        ),
        widget=forms.ClearableFileInput(attrs={"accept": ".pdf,.png,.jpg,.jpeg"}),
    )


class ReportParameterForm(AccessibleFormMixin, forms.Form):
    """Single structured test parameter row with observed value and reference range."""

    test_name = forms.CharField(
        max_length=120,
        required=False,
        label="Test name",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Complete Blood Count"}),
    )
    parameter_name = forms.CharField(
        max_length=120,
        required=False,
        label="Parameter",
        widget=forms.TextInput(attrs={"placeholder": "e.g. Hemoglobin"}),
    )
    observed_value = forms.CharField(
        max_length=60,
        required=False,
        label="Observed value",
        widget=forms.TextInput(attrs={"placeholder": "e.g. 13.8"}),
    )
    unit = forms.CharField(
        max_length=40,
        required=False,
        label="Unit",
        widget=forms.TextInput(attrs={"placeholder": "e.g. g/dL"}),
    )
    reference_range = forms.CharField(
        max_length=80,
        required=False,
        label="Reference range",
        widget=forms.TextInput(attrs={"placeholder": "e.g. 12.0 - 15.5 g/dL"}),
    )

    def clean(self) -> dict:
        """Require core result fields whenever a parameter row is partially filled."""
        cleaned = super().clean()
        fields = ("test_name", "parameter_name", "observed_value", "reference_range")
        values = [bool((cleaned.get(name) or "").strip()) for name in fields]
        if any(values) and not all(values):
            raise forms.ValidationError(
                "Fill test name, parameter, observed value, and reference range for entered rows."
            )
        return cleaned


ReportParameterFormSet = forms.formset_factory(ReportParameterForm, extra=4, can_delete=False)
