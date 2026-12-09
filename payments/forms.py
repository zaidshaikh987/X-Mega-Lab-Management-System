"""Forms for selecting payment mode at Step 4 of the booking flow."""

from django import forms

from core.choices import PaymentMode
from core.forms import AccessibleFormMixin


class PaymentCheckoutForm(AccessibleFormMixin, forms.Form):
    """Capture payment mode and idempotency key for an appointment."""

    mode = forms.ChoiceField(
        choices=PaymentMode.choices,
        widget=forms.RadioSelect,
        initial=PaymentMode.ONLINE_DEMO,
        label="Choose how you would like to pay",
    )
    idempotency_key = forms.CharField(
        max_length=64,
        widget=forms.HiddenInput,
    )

    def _apply_accessibility_attrs(self) -> None:
        """Keep radio choices styled cleanly."""
        super()._apply_accessibility_attrs()
        self.fields["mode"].widget.attrs["class"] = "list-unstyled mb-0"
