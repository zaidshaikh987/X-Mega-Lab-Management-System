"""Forms for selecting tests, slots, and collection mode in the booking wizard."""

from django import forms
from django.core.exceptions import ValidationError

from accounts.models import LabStaff
from catalog.models import Test, TestPackage
from core.choices import CollectionType
from core.forms import AccessibleFormMixin
from core.utils import format_slot_date, format_slot_window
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
            option["attrs"]["data-item-label"] = catalog_item.name
            if hasattr(catalog_item, "fasting_required"):
                fasting = (catalog_item.fasting_hours or 8) if catalog_item.fasting_required else 0
            else:
                fasting = max(
                    (
                        (t.fasting_hours or 8) if t.fasting_required else 0
                        for t in catalog_item.tests.all()
                    ),
                    default=0,
                )
            option["attrs"]["data-fasting-hours"] = str(fasting)
            option["attrs"][
                "data-search"
            ] = f"{catalog_item.name} {getattr(catalog_item, 'category', '')}".lower()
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
        option["attrs"]["data-slot-date"] = slot_item.slot_date.isoformat()
        option["attrs"]["data-slot-day"] = format_slot_date(slot_item.slot_date)
        option["attrs"]["data-slot-window"] = format_slot_window(
            slot_item.start_time, slot_item.end_time
        )
        option["attrs"]["data-seats"] = str(slot_item.remaining_capacity)
        option["attrs"]["data-full"] = "1" if slot_item.is_full else "0"
        if slot_item.is_full:
            option["attrs"]["disabled"] = True
            option["label"] = f"{slot_item.display_label} — Full"
        else:
            seats = slot_item.remaining_capacity
            option["label"] = f"{slot_item.display_label} ({seats} seats left)"
        return option


class SlotCapacityChoiceField(forms.ModelChoiceField):
    """ModelChoiceField rendering consistent human dates and seat counts."""

    def label_from_instance(self, obj: TimeSlot) -> str:
        """Display readable slot label with seat availability."""
        if obj.is_full:
            return f"{obj.display_label} — Full"
        return f"{obj.display_label} ({obj.remaining_capacity} seats left)"


class CartItemSelectionForm(AccessibleFormMixin, forms.Form):
    """Step 1 form selecting diagnostic tests and health packages."""

    test_ids = forms.ModelMultipleChoiceField(
        queryset=Test.objects.filter(is_active=True).order_by("name"),
        required=False,
        widget=PriceCheckboxSelectMultiple,
        label="Individual tests",
    )
    package_ids = forms.ModelMultipleChoiceField(
        queryset=TestPackage.objects.filter(is_active=True)
        .prefetch_related("tests")
        .order_by("name"),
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

    slot = SlotCapacityChoiceField(
        queryset=TimeSlot.objects.none(),
        label="New appointment time slot",
        empty_label=None,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["slot"].queryset = get_booking_slots_queryset()


class SampleLookupForm(AccessibleFormMixin, forms.Form):
    """Form allowing staff to locate a sample by code or QR token."""

    code = forms.CharField(
        max_length=120,
        label="Sample code or QR link",
        help_text="Scan the sample QR or enter the sample ID (for example, CLB-20261215-A1B2C3).",
    )


class HomeCollectionAssignForm(AccessibleFormMixin, forms.Form):
    """Form allowing staff to assign a phlebotomist and ETA for home collection."""

    assigned_staff = forms.ModelChoiceField(
        queryset=LabStaff.objects.select_related("user").filter(user__is_active=True),
        label="Assigned phlebotomist / staff",
        empty_label="Select lab staff member",
    )
    estimated_arrival = forms.DateTimeField(
        required=False,
        label="Estimated arrival time",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        help_text="Expected arrival date and time for home sample pickup.",
    )
    note = forms.CharField(
        required=False,
        label="Dispatch note",
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Optional pickup coordination update for the patient.",
    )
