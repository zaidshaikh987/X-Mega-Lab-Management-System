"""Write operations and authentication throttling for accounts."""

import logging
from dataclasses import dataclass
from datetime import date

from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db import transaction

from accounts.models import LabStaff, Patient, User

logger = logging.getLogger(__name__)

LOGIN_THROTTLE_LIMIT = 5
LOGIN_THROTTLE_SECONDS = 600


@dataclass(frozen=True)
class RegistrationPayload:
    """Bundled fields required to register a new patient account."""

    email: str
    mobile: str
    password: str
    full_name: str
    dob: date | None
    gender: str
    address: str


@dataclass(frozen=True)
class ProfilePayload:
    """Bundled fields permitted when updating a patient profile."""

    full_name: str
    mobile: str
    dob: date | None
    gender: str
    address: str


@dataclass(frozen=True)
class StaffCreationPayload:
    """Bundled fields required to create a new laboratory staff account."""

    email: str
    mobile: str
    password: str
    designation: str


@dataclass(frozen=True)
class AuthOutcome:
    """Typed result for throttled authentication attempts."""

    user: User | None
    error_message: str = ""


def _throttle_key(identifier: str) -> str:
    """Build normalized cache key for login attempt tracking."""
    return f"login_fail:{identifier.strip().lower()}"


def is_login_throttled(identifier: str) -> bool:
    """Return True when failed logins for identifier reached the lockout threshold."""
    if not identifier:
        return False
    attempts = cache.get(_throttle_key(identifier), 0)
    return int(attempts) >= LOGIN_THROTTLE_LIMIT


def record_failed_login(identifier: str) -> int:
    """Increment failed login counter and return updated failure count."""
    key = _throttle_key(identifier)
    current = int(cache.get(key, 0)) + 1
    cache.set(key, current, timeout=LOGIN_THROTTLE_SECONDS)
    return current


def clear_login_attempts(identifier: str) -> None:
    """Reset failed login counter after a successful authentication."""
    if identifier:
        cache.delete(_throttle_key(identifier))


def authenticate_with_throttle(request, identifier: str, password: str) -> AuthOutcome:
    """Authenticate by email or username while enforcing 5-attempt lockout."""
    cleaned_id = identifier.strip()
    if is_login_throttled(cleaned_id):
        logger.warning("Throttled login attempt identifier=%s", cleaned_id)
        return AuthOutcome(
            user=None,
            error_message="Too many failed login attempts. Try again in 10 minutes.",
        )
    matched_user = User.objects.filter(email__iexact=cleaned_id).first()
    auth_username = matched_user.username if matched_user else cleaned_id
    if matched_user and not matched_user.is_active:
        return AuthOutcome(
            user=None,
            error_message="This account is deactivated. Contact the lab front desk.",
        )
    user = authenticate(request, username=auth_username, password=password)
    if user is None:
        record_failed_login(cleaned_id)
        return AuthOutcome(
            user=None,
            error_message="Invalid email/username or password.",
        )
    clear_login_attempts(cleaned_id)
    return AuthOutcome(user=user)


def register_patient(payload: RegistrationPayload) -> Patient:
    """Create a User with PATIENT role and linked Patient profile atomically."""
    with transaction.atomic():
        user = User.objects.create_patient(
            username=payload.email.strip().lower(),
            email=payload.email.strip().lower(),
            mobile=payload.mobile.strip(),
            password=payload.password,
        )
        patient = Patient.objects.create(
            user=user,
            full_name=payload.full_name.strip(),
            dob=payload.dob,
            gender=payload.gender,
            address=payload.address.strip(),
        )
        logger.info("Patient registered user_id=%s patient_id=%s", user.pk, patient.pk)
        return patient


def update_patient_profile(patient: Patient, payload: ProfilePayload) -> Patient:
    """Update Patient fields and linked User mobile inside a transaction."""
    with transaction.atomic():
        patient.full_name = payload.full_name.strip()
        patient.dob = payload.dob
        patient.gender = payload.gender
        patient.address = payload.address.strip()
        patient.save(update_fields=["full_name", "dob", "gender", "address"])
        new_mobile = payload.mobile.strip()
        if patient.user.mobile != new_mobile:
            patient.user.mobile = new_mobile
            patient.user.save(update_fields=["mobile"])
        logger.info("Patient profile updated user_id=%s", patient.user_id)
        return patient


def _toggle_user_active(user: User, account_type: str) -> bool:
    """Flip user active status inside an atomic transaction and log the change."""
    with transaction.atomic():
        user.is_active = not user.is_active
        user.save(update_fields=["is_active"])
        logger.info(
            "%s account active state changed user_id=%s is_active=%s",
            account_type,
            user.pk,
            user.is_active,
        )
        return user.is_active


def toggle_patient_active(patient: Patient) -> Patient:
    """Toggle a patient user account's active status inside a transaction."""
    _toggle_user_active(patient.user, "Patient")
    return patient


def create_lab_staff(payload: StaffCreationPayload) -> LabStaff:
    """Create a User with STAFF role and linked LabStaff profile atomically."""
    with transaction.atomic():
        normalized_email = payload.email.strip().lower()
        user = User.objects.create_staff(
            username=normalized_email,
            email=normalized_email,
            mobile=payload.mobile.strip(),
            password=payload.password,
        )
        lab_staff = LabStaff.objects.create(
            user=user,
            designation=payload.designation.strip(),
        )
        logger.info("Lab staff created user_id=%s staff_id=%s", user.pk, lab_staff.pk)
        return lab_staff


def toggle_staff_active(lab_staff: LabStaff) -> LabStaff:
    """Toggle a lab staff user account's active status inside a transaction."""
    _toggle_user_active(lab_staff.user, "Lab staff")
    return lab_staff
