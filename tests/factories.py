"""Factories mirroring the seed data shape."""

from datetime import date, time, timedelta
from decimal import Decimal

import factory
from django.contrib.auth import get_user_model

from accounts.models import LabStaff, Patient
from booking.models import Appointment, AppointmentItem
from catalog.models import Test, TestPackage
from scheduling.models import TimeSlot

User = get_user_model()


class UserFactory(factory.django.DjangoModelFactory):
    """Base user."""

    class Meta:
        model = User
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"user{n}@example.test")
    email = factory.LazyAttribute(lambda o: o.username)
    mobile = factory.Sequence(lambda n: f"90000{n:05d}")

    @factory.post_generation
    def password(self, create, extracted, **_kwargs):
        """Hash password cleanly without triggering factory_boy deprecation warnings."""
        raw_password = extracted or "CorrectHorse9Battery"
        self.set_password(raw_password)
        if create:
            self.save(update_fields=["password"])


class PatientFactory(factory.django.DjangoModelFactory):
    """Patient profile."""

    class Meta:
        model = Patient

    user = factory.SubFactory(UserFactory)
    full_name = factory.Faker("name")
    gender = "FEMALE"
    address = factory.Faker("street_address")


class LabStaffFactory(factory.django.DjangoModelFactory):
    """Staff profile."""

    class Meta:
        model = LabStaff

    user = factory.SubFactory(UserFactory)
    designation = "Technician"


class TestFactory(factory.django.DjangoModelFactory):
    """Catalog test."""

    class Meta:
        model = Test

    name = factory.Sequence(lambda n: f"Test {n}")
    category = "Biochemistry"
    sample_type = "Blood"
    fasting_required = False
    report_time = "4 hours"
    price = Decimal("250.00")


class TestPackageFactory(factory.django.DjangoModelFactory):
    """Health package."""

    class Meta:
        model = TestPackage

    name = factory.Sequence(lambda n: f"Package {n}")
    description = "Routine screening"
    price = Decimal("1500.00")


class TimeSlotFactory(factory.django.DjangoModelFactory):
    """Open slot."""

    class Meta:
        model = TimeSlot

    slot_date = factory.LazyFunction(lambda: date.today() + timedelta(days=2))
    start_time = time(10, 0)
    end_time = time(10, 30)
    max_bookings = 5


class AppointmentFactory(factory.django.DjangoModelFactory):
    """Booked appointment."""

    class Meta:
        model = Appointment

    patient = factory.SubFactory(PatientFactory)
    slot = factory.SubFactory(TimeSlotFactory)
    collection_type = "LAB_VISIT"
    status = "BOOKED"
    total_amount = Decimal("250.00")


class AppointmentItemFactory(factory.django.DjangoModelFactory):
    """Single line on an appointment."""

    class Meta:
        model = AppointmentItem

    appointment = factory.SubFactory(AppointmentFactory)
    test = factory.SubFactory(TestFactory)
    unit_price = Decimal("250.00")
