"""Tests for accounts services including registration and login throttling."""

import pytest
from django.core.cache import cache

from accounts.models import Patient, User
from accounts.services import (
    ProfilePayload,
    RegistrationPayload,
    clear_login_attempts,
    is_login_throttled,
    record_failed_login,
    register_patient,
    update_patient_profile,
)
from core.choices import Gender, Role


@pytest.mark.django_db
def test_register_patient_service_creates_user_and_patient():
    """Create User(PATIENT) and Patient atomically via register_patient."""
    payload = RegistrationPayload(
        email="newpatient@example.test",
        mobile="9876501234",
        password="CorrectHorse9Battery",
        full_name="Ravi Kumar",
        dob=None,
        gender=Gender.MALE,
        address="42 MG Road",
    )
    created = register_patient(payload)
    assert isinstance(created, Patient)
    assert created.user.role == Role.PATIENT
    assert created.user.check_password("CorrectHorse9Battery")
    assert User.objects.filter(email="newpatient@example.test").count() == 1


@pytest.mark.django_db
def test_update_patient_profile_service(patient):
    """Update patient details and mobile atomically."""
    payload = ProfilePayload(
        full_name="Asha M. Menon",
        mobile="9876543999",
        dob=None,
        gender=Gender.FEMALE,
        address="99 Lake View",
    )
    updated = update_patient_profile(patient, payload)
    updated.refresh_from_db()
    assert updated.full_name == "Asha M. Menon"
    assert updated.user.mobile == "9876543999"
    assert updated.address == "99 Lake View"


def test_login_throttling_triggers_after_five_failures():
    """Throttle user after 5 failed login attempts and clear on success."""
    cache.clear()
    username = "patient@example.test"
    assert not is_login_throttled(username)
    for _ in range(4):
        record_failed_login(username)
        assert not is_login_throttled(username)
    record_failed_login(username)
    assert is_login_throttled(username)
    clear_login_attempts(username)
    assert not is_login_throttled(username)
