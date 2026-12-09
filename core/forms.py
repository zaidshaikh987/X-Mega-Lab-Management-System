"""Base form mixin adding Bootstrap classes and accessible aria-describedby links."""

from django import forms


class AccessibleFormMixin:
    """Apply front-desk Bootstrap widget classes and aria-describedby attributes."""

    def _apply_accessibility_attrs(self) -> None:
        """Attach CSS classes and hint/error descriptions to every form widget."""
        for name, field in self.fields.items():
            widget = field.widget
            css_class = (
                "form-check-input"
                if isinstance(widget, forms.CheckboxInput)
                else ("form-select" if isinstance(widget, forms.Select) else "form-control")
            )
            existing = widget.attrs.get("class", "")
            widget.attrs["class"] = f"{existing} {css_class}".strip()
            widget.attrs["aria-describedby"] = f"id_{name}_hint id_{name}_errors"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_accessibility_attrs()
