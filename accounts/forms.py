"""Forms for patient registration, sign-in, and profile updates."""

from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from accounts.models import Patient, User
from core.choices import Gender, Role
from core.forms import AccessibleFormMixin
from core.validators import validate_mobile


def _validate_unique_email(raw_email: str) -> str:
    """Reject duplicate email addresses regardless of letter case."""
    email = raw_email.strip().lower()
    if User.objects.filter(email__iexact=email).exists():
        raise ValidationError("An account with this email already exists.")
    return email


def _validate_unique_mobile(raw_mobile: str) -> str:
    """Reject duplicate mobile numbers."""
    mobile = raw_mobile.strip()
    if User.objects.filter(mobile=mobile).exists():
        raise ValidationError("An account with this mobile number already exists.")
    return mobile


class _NewUserValidationMixin:
    """Shared validation for account forms setting email, mobile, and passwords."""

    def clean_email(self) -> str:
        """Ensure email is unique across all users."""
        return _validate_unique_email(self.cleaned_data["email"])

    def clean_mobile(self) -> str:
        """Ensure mobile is unique across all users."""
        return _validate_unique_mobile(self.cleaned_data["mobile"])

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


class PatientRegistrationForm(_NewUserValidationMixin, AccessibleFormMixin, forms.Form):
    """Form validating new patient or lab staff registration details."""

    REGISTRATION_ROLE_CHOICES = [
        (Role.PATIENT, "Patient"),
        (Role.STAFF, "Lab Staff"),
    ]

    account_type = forms.ChoiceField(
        choices=REGISTRATION_ROLE_CHOICES,
        initial=Role.PATIENT,
        required=False,
        label="Register as",
        widget=forms.RadioSelect,
        help_text="Choose Patient to book tests or Lab Staff to manage samples.",
    )
    full_name = forms.CharField(
        max_length=150,
        required=False,
        label="Full name",
        help_text="Enter the name that should appear on your lab reports.",
    )
    designation = forms.CharField(
        max_length=120,
        required=False,
        label="Lab designation",
        help_text="Required for lab staff (e.g. Phlebotomist or Lab Technician).",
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
        initial=Gender.FEMALE,
        required=False,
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

    def _apply_accessibility_attrs(self) -> None:
        """Keep radio-group styling clean while applying accessible attributes."""
        super()._apply_accessibility_attrs()
        self.fields["account_type"].widget.attrs["class"] = "list-unstyled lab-wizard-modes mb-0"

    def _validate_role_fields(self, cleaned: dict, account_type: str) -> None:
        """Enforce required profile fields for the chosen registration role."""
        if account_type == Role.STAFF:
            if not (cleaned.get("designation") or "").strip():
                self.add_error("designation", "Enter your lab designation.")
            return
        if not (cleaned.get("full_name") or "").strip():
            self.add_error("full_name", "Enter your full name.")
        if not cleaned.get("gender"):
            self.add_error("gender", "Select a gender.")

    def clean(self) -> dict:
        """Validate password confirmation and role-specific profile fields."""
        cleaned = super().clean()
        account_type = cleaned.get("account_type") or Role.PATIENT
        cleaned["account_type"] = account_type
        self._validate_role_fields(cleaned, account_type)
        return cleaned


class StaffCreationForm(_NewUserValidationMixin, AccessibleFormMixin, forms.Form):
    """Administrator form for onboarding a new laboratory staff account."""

    email = forms.EmailField(
        label="Work email address",
        help_text="Used by the staff member to sign in.",
    )
    mobile = forms.CharField(
        max_length=15,
        label="Mobile number",
        validators=[validate_mobile],
        help_text="10-digit contact number for coordination.",
    )
    designation = forms.CharField(
        max_length=100,
        label="Designation",
        help_text="Example: Senior Phlebotomist or Lab Technician.",
    )
    password1 = forms.CharField(
        label="Temporary password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="At least 8 characters; share securely with the staff member.",
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )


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
