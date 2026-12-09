"""Forms for admin catalog management."""

from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from catalog.models import Test, TestPackage
from core.forms import AccessibleFormMixin


class TestForm(AccessibleFormMixin, forms.ModelForm):
    """Form validating diagnostic test creation and updates."""

    class Meta:
        model = Test
        fields = (
            "name",
            "category",
            "sample_type",
            "fasting_required",
            "fasting_hours",
            "report_time",
            "price",
            "preparation_notes",
            "is_active",
        )
        labels = {
            "name": "Test name",
            "category": "Category",
            "sample_type": "Sample type",
            "fasting_required": "Fasting required",
            "fasting_hours": "Fasting hours",
            "report_time": "Report turnaround",
            "price": "Price (INR)",
            "preparation_notes": "Preparation instructions",
            "is_active": "Active in catalog",
        }
        help_texts = {
            "report_time": "Example: 6 hours, Same day, or 24 hours.",
            "fasting_hours": "Enter required fasting hours if fasting applies.",
        }
        widgets = {
            "preparation_notes": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_name(self) -> str:
        """Ensure test name is unique regardless of letter case."""
        name = self.cleaned_data["name"].strip()
        qs = Test.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A test with this name already exists.")
        return name

    def clean_price(self) -> Decimal:
        """Reject zero or negative prices."""
        price = self.cleaned_data["price"]
        if price <= Decimal("0.00"):
            raise ValidationError("Price must be greater than zero.")
        return price


class TestPackageForm(AccessibleFormMixin, forms.ModelForm):
    """Form validating bundled health package creation and updates."""

    tests = forms.ModelMultipleChoiceField(
        queryset=Test.objects.filter(is_active=True).order_by("name"),
        widget=forms.CheckboxSelectMultiple,
        label="Included tests",
    )

    class Meta:
        model = TestPackage
        fields = ("name", "description", "price", "tests", "is_active")
        labels = {
            "name": "Package name",
            "description": "Summary",
            "price": "Package price (INR)",
            "is_active": "Active in catalog",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def _apply_accessibility_attrs(self) -> None:
        """Preserve CheckboxSelectMultiple styling without forcing form-control."""
        super()._apply_accessibility_attrs()
        self.fields["tests"].widget.attrs["class"] = "list-unstyled mb-0"

    def clean_name(self) -> str:
        """Ensure package name is unique regardless of letter case."""
        name = self.cleaned_data["name"].strip()
        qs = TestPackage.objects.filter(name__iexact=name)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError("A package with this name already exists.")
        return name

    def clean_price(self) -> Decimal:
        """Reject zero or negative package prices."""
        price = self.cleaned_data["price"]
        if price <= Decimal("0.00"):
            raise ValidationError("Package price must be greater than zero.")
        return price
