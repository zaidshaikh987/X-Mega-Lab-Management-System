"""Forms for patient registration, sign-in, and profile updates."""

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from accounts.models import Patient, User
from core.choices import Gender
from core.forms import AccessibleFormMixin
from core.validators import validate_mobile


class PatientRegistrationForm(AccessibleFormMixin, forms.Form):
    """Form validating new patient registration details."""

    full_name = forms.CharField(
        max_length=150,
        label="Full name",
        help_text="Enter the name that should appear on your lab reports.",
    )
    email = forms.EmailField(
        label="Email address",
        help_text="We send appointment confirmations and report alerts here.",
    )
    mobile = forms.CharField(
        max_length=15,
        label="Mobile number",
        validators=[validate_mobile],
        help_text="10-digit mobile number for collection coordination.",
    )
    dob = forms.DateField(
        required=False,
        label="Date of birth",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Optional. Used to display age on lab reports.",
    )
    gender = forms.ChoiceField(
        choices=Gender.choices,
        label="Gender",
    )
    address = forms.CharField(
        required=False,
        label="Address",
        widget=forms.Textarea(attrs={"rows": 2}),
        help_text="Required only if you prefer home sample collection.",
    )
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="At least 8 characters; avoid common words or numbers only.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def clean_email(self) -> str:
        """Reject duplicate email addresses regardless of letter case."""
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_mobile(self) -> str:
        """Reject duplicate mobile numbers."""
        mobile = self.cleaned_data["mobile"].strip()
        if User.objects.filter(mobile=mobile).exists():
            raise ValidationError("An account with this mobile number already exists.")
        return mobile

    def clean_password1(self) -> str:
        """Validate password strength against Django password validators."""
        password = self.cleaned_data["password1"]
        validate_password(password)
        return password

    def clean(self) -> dict:
        """Verify password confirmation matches."""
        cleaned = super().clean()
        first = cleaned.get("password1")
        second = cleaned.get("password2")
        if first and second and first != second:
            self.add_error("password2", "The two password fields did not match.")
        return cleaned


class PatientLoginForm(AccessibleFormMixin, forms.Form):
    """Form capturing login identifier and password."""

    username = forms.CharField(
        max_length=150,
        label="Email or username",
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
    )
    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )


class PatientProfileForm(AccessibleFormMixin, forms.ModelForm):
    """Form allowing a patient to update demographic details and mobile number."""

    mobile = forms.CharField(
        max_length=15,
        label="Mobile number",
        validators=[validate_mobile],
        help_text="10-digit mobile number for collection coordination.",
    )

    class Meta:
        model = Patient
        fields = ("full_name", "dob", "gender", "address")
        labels = {
            "full_name": "Full name",
            "dob": "Date of birth",
            "gender": "Gender",
            "address": "Home address",
        }
        widgets = {
            "dob": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["mobile"].initial = self.instance.user.mobile

    def clean_mobile(self) -> str:
        """Ensure updated mobile number does not belong to another user."""
        mobile = self.cleaned_data["mobile"].strip()
        clash = User.objects.filter(mobile=mobile).exclude(pk=self.instance.user_id)
        if clash.exists():
            raise ValidationError("This mobile number is already linked to another account.")
        return mobile
