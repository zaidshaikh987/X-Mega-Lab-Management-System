"""Tests for User, Patient, LabStaff models and UserManager."""

from datetime import date

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from freezegun import freeze_time

from accounts.models import LabStaff, Patient, User
from core.choices import Gender, Role
from tests.factories import LabStaffFactory, PatientFactory


@pytest.mark.django_db
def test_create_patient_user_hashes_password_and_sets_role():
    """Verify create_patient sets PATIENT role and hashes password."""
    user = User.objects.create_patient(
        username="asha@example.test",
        email="asha@example.test",
        mobile="9876543210",
        password="CorrectHorse9Battery",
    )
    assert user.role == Role.PATIENT
    assert not user.is_staff
    assert not user.is_superuser
    assert user.password != "CorrectHorse9Battery"
    assert user.check_password("CorrectHorse9Battery")
    assert str(user) == "asha@example.test (PATIENT)"


@pytest.mark.django_db
def test_create_staff_and_superuser_roles():
    """Verify create_staff and create_superuser set expected flags and roles."""
    staff_user = User.objects.create_staff(
        username="tech@example.test",
        email="tech@example.test",
        mobile="9876543211",
        password="CorrectHorse9Battery",
    )
    admin_user = User.objects.create_superuser(
        username="admin@example.test",
        email="admin@example.test",
        mobile="9876543212",
        password="CorrectHorse9Battery",
    )
    regular_user = User.objects.create_user(
        username="reg@example.test",
        email="reg@example.test",
        mobile="9876543213",
        password="CorrectHorse9Battery",
    )
    assert staff_user.role == Role.STAFF
    assert staff_user.is_staff
    assert not staff_user.is_superuser
    assert admin_user.role == Role.ADMIN
    assert admin_user.is_staff
    assert admin_user.is_superuser
    assert regular_user.role == Role.PATIENT


@pytest.mark.django_db
def test_user_manager_rejects_missing_fields_and_bad_superuser_flags():
    """Ensure manager rejects missing required attributes or invalid superuser flags."""
    with pytest.raises(ValueError):
        User.objects.create_user("", "a@example.test", "9876543210", "pw")
    with pytest.raises(ValueError):
        User.objects.create_user("a", "", "9876543210", "pw")
    with pytest.raises(ValueError):
        User.objects.create_user("a", "a@example.test", "", "pw")
    with pytest.raises(ValueError):
        User.objects.create_superuser("su", "su@example.test", "9876543210", "pw", is_staff=False)
    with pytest.raises(ValueError):
        User.objects.create_superuser(
            "su2", "su2@example.test", "9876543219", "pw", is_superuser=False
        )


@pytest.mark.django_db
def test_duplicate_email_and_mobile_rejected():
    """Ensure unique constraints enforce distinct email and mobile."""
    User.objects.create_patient(
        username="one@example.test",
        email="one@example.test",
        mobile="9876543210",
        password="CorrectHorse9Battery",
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_patient(
            username="two@example.test",
            email="one@example.test",
            mobile="9876543219",
            password="CorrectHorse9Battery",
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.create_patient(
            username="three@example.test",
            email="three@example.test",
            mobile="9876543210",
            password="CorrectHorse9Battery",
        )


@pytest.mark.django_db
def test_invalid_mobile_fails_full_clean():
    """Reject malformed mobile numbers on model validation."""
    user = User(
        username="bad@example.test",
        email="bad@example.test",
        mobile="123",
    )
    user.set_password("CorrectHorse9Battery")
    with pytest.raises(ValidationError):
        user.full_clean()


@freeze_time("2026-06-15")
@pytest.mark.django_db
def test_patient_age_property_and_str(patient):
    """Compute patient age accurately across birthday boundaries."""
    patient.dob = date(1984, 5, 1)
    patient.save(update_fields=["dob"])
    assert patient.age == 42

    patient.dob = date(1984, 8, 1)
    patient.save(update_fields=["dob"])
    assert patient.age == 41

    patient.dob = None
    patient.save(update_fields=["dob"])
    assert patient.age is None
    assert str(patient) == "Asha Menon"


@pytest.mark.django_db
def test_lab_staff_str_and_factories(staff):
    """Verify LabStaff string representation and factory construction."""
    assert "Phlebotomist" in str(staff)
    assert isinstance(staff, LabStaff)
    assert Gender.FEMALE in Gender.values
    created_patient = PatientFactory()
    created_staff = LabStaffFactory()
    assert Patient.objects.filter(pk=created_patient.pk).exists()
    assert LabStaff.objects.filter(pk=created_staff.pk).exists()
