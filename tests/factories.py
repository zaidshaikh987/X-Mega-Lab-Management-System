"""Factories mirroring the seed data shape."""

import factory
from django.contrib.auth import get_user_model

from accounts.models import LabStaff, Patient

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
