"""Forms for selecting payment mode, gateway method, and idempotency token."""

from django import forms

from core.choices import GatewayMethod, PaymentMode
from core.forms import AccessibleFormMixin

ONLINE_METHODS = [
    (GatewayMethod.UPI, GatewayMethod.UPI.label),
    (GatewayMethod.CARD, GatewayMethod.CARD.label),
    (GatewayMethod.NETBANKING, GatewayMethod.NETBANKING.label),
    (GatewayMethod.WALLET, GatewayMethod.WALLET.label),
]


class PaymentCheckoutForm(AccessibleFormMixin, forms.Form):
    """Capture payment mode, sandbox gateway method, note, and idempotency key."""

    mode = forms.ChoiceField(
        choices=PaymentMode.choices,
        widget=forms.RadioSelect,
        initial=PaymentMode.ONLINE_DEMO,
        label="Choose how you would like to pay",
    )
    gateway_method = forms.ChoiceField(
        choices=ONLINE_METHODS,
        required=False,
        initial=GatewayMethod.UPI,
        label="Payment channel (for online checkout)",
    )
    gateway_note = forms.CharField(
        max_length=100,
        required=False,
        label="Sandbox UPI ID or masked card reference",
        help_text="Optional sandbox note (e.g. demo@upi or Card ending 4242).",
    )
    idempotency_key = forms.CharField(
        max_length=64,
        widget=forms.HiddenInput,
    )

    def _apply_accessibility_attrs(self) -> None:
        """Keep radio choices styled cleanly."""
        super()._apply_accessibility_attrs()
        self.fields["mode"].widget.attrs["class"] = "list-unstyled mb-0"
