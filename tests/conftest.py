"""Shared fixtures. Keep every fixture minimal and single-purpose."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from accounts.models import LabStaff, Patient
from catalog.models import Test
from scheduling.models import TimeSlot

User = get_user_model()

PASSWORD = "CorrectHorse9Battery"


@pytest.fixture
def client() -> Client:
    """Anonymous client."""
    return Client()


@pytest.fixture
def patient(db) -> Patient:
    """A patient with a linked user."""
    user = User.objects.create_patient(
        username="patient@example.test",
        email="patient@example.test",
        mobile="9876543210",
        password=PASSWORD,
    )
    return Patient.objects.create(
        user=user, full_name="Asha Menon", gender="FEMALE", address="12 Hill Road"
    )


@pytest.fixture
def staff(db) -> LabStaff:
    """A lab staff member."""
    user = User.objects.create_staff(
        username="staff@example.test",
        email="staff@example.test",
        mobile="9876543211",
        password=PASSWORD,
    )
    return LabStaff.objects.create(user=user, designation="Phlebotomist")


@pytest.fixture
def admin_user(db):
    """An administrator."""
    return User.objects.create_superuser(
        username="admin@example.test",
        email="admin@example.test",
        mobile="9876543212",
        password=PASSWORD,
    )


@pytest.fixture
def patient_client(patient) -> Client:
    """Client logged in as the patient."""
    client = Client()
    client.force_login(patient.user)
    return client


@pytest.fixture
def staff_client(staff) -> Client:
    """Client logged in as staff."""
    client = Client()
    client.force_login(staff.user)
    return client


@pytest.fixture
def admin_client(admin_user) -> Client:
    """Client logged in as admin."""
    client = Client()
    client.force_login(admin_user)
    return client


@pytest.fixture
def sample_test(db) -> Test:
    """A cheap, available test."""
    return Test.objects.create(
        name="Complete Blood Count",
        category="Haematology",
        sample_type="Blood",
        fasting_required=False,
        report_time="6 hours",
        price="350.00",
    )


@pytest.fixture
def future_slot(db) -> TimeSlot:
    """A slot with spare capacity, two days out."""
    from datetime import date, time, timedelta

    day = date.today() + timedelta(days=2)
    return TimeSlot.objects.create(
        slot_date=day,
        start_time=time(9, 0),
        end_time=time(9, 30),
        max_bookings=3,
    )
