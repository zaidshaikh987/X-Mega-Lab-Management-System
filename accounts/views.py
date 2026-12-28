"""Thin HTTP views for registration, authentication, profile, and history."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import FormView, TemplateView, UpdateView

from accounts.forms import PatientLoginForm, PatientProfileForm, PatientRegistrationForm
from accounts.selectors import (
    get_patient_for_user,
    get_patient_queryset,
    list_patient_appointments,
)
from accounts.services import (
    ProfilePayload,
    RegistrationPayload,
    StaffCreationPayload,
    authenticate_with_throttle,
    create_lab_staff,
    register_patient,
    update_patient_profile,
)
from core.choices import Role
from core.mixins import NeverCacheMixin, RedirectAuthenticatedMixin, RoleRequiredMixin


class PatientRegisterView(RedirectAuthenticatedMixin, FormView):
    """Allow a new patient to register and sign in immediately."""

    template_name = "accounts/register.html"
    form_class = PatientRegistrationForm
    success_url = reverse_lazy("home")

    def form_valid(self, form):
        """Register the patient or lab staff member and establish a session."""
        cleaned = form.cleaned_data
        if cleaned.get("account_type") == Role.STAFF:
            staff = create_lab_staff(
                StaffCreationPayload(
                    email=cleaned["email"],
                    mobile=cleaned["mobile"],
                    password=cleaned["password1"],
                    designation=cleaned["designation"],
                )
            )
            login(self.request, staff.user)
            messages.success(
                self.request,
                "Lab staff account created. Welcome to CityLab Diagnostics.",
            )
            return redirect("staff:queue")

        payload = RegistrationPayload(
            email=cleaned["email"],
            mobile=cleaned["mobile"],
            password=cleaned["password1"],
            full_name=cleaned["full_name"],
            dob=cleaned.get("dob"),
            gender=cleaned["gender"],
            address=cleaned.get("address", ""),
        )
        patient = register_patient(payload)
        login(self.request, patient.user)
        messages.success(self.request, "Account created. Welcome to CityLab Diagnostics.")
        return super().form_valid(form)


def _default_login_redirect(user) -> str:
    """Route authenticated user to their primary workspace based on role."""
    if user.is_superuser or getattr(user, "role", None) == Role.ADMIN:
        return "dashboard:index"
    if getattr(user, "role", None) == Role.STAFF:
        return "staff:queue"
    return "home"


class PatientLoginView(RedirectAuthenticatedMixin, FormView):
    """Sign in an active user with cache-based login throttling."""

    template_name = "accounts/login.html"
    form_class = PatientLoginForm

    def get_context_data(self, **kwargs) -> dict:
        """Include env-gated demo account details when enabled for live demos."""
        context = super().get_context_data(**kwargs)
        show_demo = bool(settings.SHOW_DEMO_CREDENTIALS and settings.DEMO_LOGIN_PASSWORD)
        context["show_demo_credentials"] = show_demo
        if show_demo:
            context["demo_password"] = settings.DEMO_LOGIN_PASSWORD
            context["demo_accounts"] = [
                {"role": "Patient", "email": "patient1@citylab.test"},
                {"role": "Lab Staff", "email": "staff1@citylab.test"},
                {"role": "Administrator", "email": "admin@citylab.test"},
            ]
        return context

    def form_valid(self, form):
        """Authenticate credentials through throttling service and redirect safely."""
        cleaned = form.cleaned_data
        outcome = authenticate_with_throttle(
            self.request,
            cleaned["username"],
            cleaned["password"],
        )
        if outcome.user is None:
            form.add_error(None, outcome.error_message)
            return self.form_invalid(form)
        login(self.request, outcome.user)
        messages.success(self.request, "Signed in successfully.")
        next_url = self.request.GET.get("next") or self.request.POST.get("next", "")
        if next_url and url_has_allowed_host_and_scheme(
            next_url, allowed_hosts={self.request.get_host()}
        ):
            return redirect(next_url)
        return redirect(_default_login_redirect(outcome.user))


class PatientLogoutView(View):
    """Sign out the authenticated user via POST only."""

    http_method_names = ["post"]

    def post(self, request):
        """Terminate current session and redirect home."""
        logout(request)
        messages.success(request, "You have been signed out.")
        return redirect("home")


class ProfileView(NeverCacheMixin, LoginRequiredMixin, TemplateView):
    """Display the signed-in user's account and patient profile."""

    template_name = "accounts/profile.html"

    def get_context_data(self, **kwargs):
        """Attach linked patient profile when present."""
        context = super().get_context_data(**kwargs)
        context["patient"] = get_patient_for_user(self.request.user)
        return context


class PatientEditView(RoleRequiredMixin, UpdateView):
    """Allow a patient to edit only their own demographic profile."""

    required_roles = (Role.PATIENT,)
    template_name = "accounts/patient_edit.html"
    form_class = PatientProfileForm
    success_url = reverse_lazy("accounts:profile")

    def get_queryset(self):
        """Return Patient queryset with user preloaded."""
        return get_patient_queryset()

    def get_object(self, queryset=None):
        """Enforce strict ownership check returning 403 for other patients."""
        patient = super().get_object(queryset)
        if not self.request.user.is_superuser and patient.user_id != self.request.user.pk:
            raise PermissionDenied("You may only update your own profile.")
        return patient

    def form_valid(self, form):
        """Persist profile updates via accounts service layer."""
        cleaned = form.cleaned_data
        payload = ProfilePayload(
            full_name=cleaned["full_name"],
            mobile=cleaned["mobile"],
            dob=cleaned.get("dob"),
            gender=cleaned["gender"],
            address=cleaned.get("address", ""),
        )
        update_patient_profile(self.object, payload)
        messages.success(self.request, "Profile updated.")
        return redirect(self.get_success_url())


class PatientHistoryView(RoleRequiredMixin, TemplateView):
    """Show the authenticated patient's own appointments newest first."""

    required_roles = (Role.PATIENT,)
    template_name = "accounts/history.html"

    def get_context_data(self, **kwargs):
        """Provide patient profile and scoped appointment list."""
        context = super().get_context_data(**kwargs)
        patient = get_patient_for_user(self.request.user)
        context["patient"] = patient
        context["appointments"] = list_patient_appointments(patient) if patient else []
        return context
