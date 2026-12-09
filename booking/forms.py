"""Forms for selecting tests, slots, and collection mode in the booking wizard."""

from datetime import date

from django import forms
from django.core.exceptions import ValidationError

from catalog.models import Test, TestPackage
from core.choices import CollectionType
from core.forms import AccessibleFormMixin
from scheduling.models import TimeSlot


class CartItemSelectionForm(AccessibleFormMixin, forms.Form):
    """Step 1 form selecting diagnostic tests and health packages."""

    test_ids = forms.ModelMultipleChoiceField(
        queryset=Test.objects.filter(is_active=True).order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Individual tests",
    )
    package_ids = forms.ModelMultipleChoiceField(
        queryset=TestPackage.objects.filter(is_active=True).order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Health packages",
    )

    def _apply_accessibility_attrs(self) -> None:
        """Use clean checkbox list styling instead of form-control."""
        super()._apply_accessibility_attrs()
        for name in ("test_ids", "package_ids"):
            self.fields[name].widget.attrs["class"] = "list-unstyled mb-0"

    def clean(self) -> dict:
        """Ensure at least one test or package is selected."""
        cleaned = super().clean()
        tests = cleaned.get("test_ids")
        packages = cleaned.get("package_ids")
        if not tests and not packages:
            raise ValidationError("Select at least one test or package to continue.")
        return cleaned


class SlotCollectionForm(AccessibleFormMixin, forms.Form):
    """Step 2 form picking an appointment slot and collection mode."""

    slot = forms.ModelChoiceField(
        queryset=TimeSlot.objects.filter(is_active=True, slot_date__gte=date.today()).order_by(
            "slot_date", "start_time"
        ),
        label="Appointment time slot",
        empty_label=None,
    )
    collection_type = forms.ChoiceField(
        choices=CollectionType.choices,
        widget=forms.RadioSelect,
        initial=CollectionType.LAB_VISIT,
        label="Sample collection mode",
    )
    address = forms.CharField(
        required=False,
        label="Home visit address",
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Required only when choosing Home collection.",
    )
    notes = forms.CharField(
        required=False,
        label="Notes for the phlebotomist",
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Optional access or fasting notes.",
    )

    def _apply_accessibility_attrs(self) -> None:
        """Keep radio inputs unstyled as form-control."""
        super()._apply_accessibility_attrs()
        self.fields["collection_type"].widget.attrs["class"] = "list-unstyled mb-0"

    def clean(self) -> dict:
        """Require address for HOME_COLLECTION and clear it for LAB_VISIT."""
        cleaned = super().clean()
        mode = cleaned.get("collection_type")
        address = (cleaned.get("address") or "").strip()
        if mode == CollectionType.HOME_COLLECTION and not address:
            self.add_error(
                "address",
                "Please enter a home address for home sample collection.",
            )
        elif mode == CollectionType.LAB_VISIT:
            cleaned["address"] = ""
        return cleaned


class RescheduleSlotForm(AccessibleFormMixin, forms.Form):
    """Form allowing staff to move an appointment to another active slot."""

    slot = forms.ModelChoiceField(
        queryset=TimeSlot.objects.filter(is_active=True, slot_date__gte=date.today()).order_by(
            "slot_date", "start_time"
        ),
        label="New appointment time slot",
        empty_label=None,
    )
