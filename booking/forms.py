"""Forms for selecting tests, slots, and collection mode in the booking wizard."""

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from catalog.models import Test, TestPackage
from core.choices import CollectionType
from core.forms import AccessibleFormMixin
from scheduling.models import TimeSlot
from scheduling.selectors import get_booking_slots_queryset


class PriceCheckboxSelectMultiple(forms.CheckboxSelectMultiple):
    """Checkbox widget attaching item price attributes for live cart totals."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        """Include data-price and formatted price suffix on each option."""
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        catalog_item = getattr(value, "instance", None)
        if catalog_item is not None:
            option["attrs"]["data-price"] = str(catalog_item.price)
            option["label"] = f"{catalog_item.name} — {catalog_item.formatted_price}"
        return option


class SlotRadioSelect(forms.RadioSelect):
    """Radio widget displaying remaining seats and disabling full slots."""

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        """Mark full slots as disabled and annotate open seat counts."""
        option = super().create_option(name, value, label, selected, index, subindex, attrs)
        slot_item = getattr(value, "instance", None)
        if slot_item is None:
            return option
        if slot_item.is_full:
            option["attrs"]["disabled"] = True
            option["label"] = f"{slot_item} — Full"
        else:
            option["label"] = f"{slot_item} ({slot_item.remaining_capacity} seats left)"
        return option


class CartItemSelectionForm(AccessibleFormMixin, forms.Form):
    """Step 1 form selecting diagnostic tests and health packages."""

    test_ids = forms.ModelMultipleChoiceField(
        queryset=Test.objects.filter(is_active=True).order_by("name"),
        required=False,
        widget=PriceCheckboxSelectMultiple,
        label="Individual tests",
    )
    package_ids = forms.ModelMultipleChoiceField(
        queryset=TestPackage.objects.filter(is_active=True).order_by("name"),
        required=False,
        widget=PriceCheckboxSelectMultiple,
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
        queryset=TimeSlot.objects.none(),
        widget=SlotRadioSelect,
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

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slot"].queryset = get_booking_slots_queryset()

    def _apply_accessibility_attrs(self) -> None:
        """Keep radio inputs unstyled as form-control."""
        super()._apply_accessibility_attrs()
        self.fields["slot"].widget.attrs["class"] = "list-unstyled mb-0"
        self.fields["collection_type"].widget.attrs["class"] = "list-unstyled mb-0"

    def clean_slot(self) -> TimeSlot:
        """Reject full or already-passed slots."""
        slot = self.cleaned_data["slot"]
        if slot.is_full:
            raise ValidationError("That time slot just filled up. Pick another.")
        return slot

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
        queryset=TimeSlot.objects.none(),
        label="New appointment time slot",
        empty_label=None,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields["slot"].queryset = TimeSlot.objects.filter(
            is_active=True, slot_date__gte=today
        ).order_by("slot_date", "start_time")
