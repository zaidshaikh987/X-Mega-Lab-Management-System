"""Forms for creating and updating scheduling time slots."""

from django import forms

from core.forms import AccessibleFormMixin
from scheduling.models import TimeSlot


class TimeSlotForm(AccessibleFormMixin, forms.ModelForm):
    """Form validating TimeSlot dates, hours, and booking capacity."""

    class Meta:
        model = TimeSlot
        fields = ("slot_date", "start_time", "end_time", "max_bookings", "is_active")
        labels = {
            "slot_date": "Date",
            "start_time": "Start time",
            "end_time": "End time",
            "max_bookings": "Maximum bookings",
            "is_active": "Available for booking",
        }
        widgets = {
            "slot_date": forms.DateInput(attrs={"type": "date"}),
            "start_time": forms.TimeInput(attrs={"type": "time"}),
            "end_time": forms.TimeInput(attrs={"type": "time"}),
        }
