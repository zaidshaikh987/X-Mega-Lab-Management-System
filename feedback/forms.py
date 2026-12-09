"""Form capturing patient rating and optional comments."""

from django import forms

from core.forms import AccessibleFormMixin
from feedback.models import Feedback

RATING_CHOICES = [
    (5, "5 — Excellent"),
    (4, "4 — Good"),
    (3, "3 — Fair"),
    (2, "2 — Needs improvement"),
    (1, "1 — Poor"),
]


class FeedbackForm(AccessibleFormMixin, forms.ModelForm):
    """Form validating a 1-to-5 rating and optional comment."""

    rating = forms.TypedChoiceField(
        choices=RATING_CHOICES,
        coerce=int,
        label="How was your visit?",
    )

    class Meta:
        model = Feedback
        fields = ("rating", "comments")
        labels = {
            "comments": "Comments (optional)",
        }
        widgets = {
            "comments": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "comments": "Tell us what went smoothly or what we can improve.",
        }
