"""Tests verifying seed_demo creates expected records and is idempotent."""

import pytest
from django.core.management import call_command

from accounts.models import LabStaff, Patient, User
from catalog.models import Test, TestPackage
from core.choices import Role
from scheduling.models import TimeSlot


@pytest.mark.django_db
def test_seed_demo_is_idempotent():
    """Calling seed_demo twice yields exact SRS seed counts without duplicates."""
    call_command("seed_demo")
    call_command("seed_demo")

    assert User.objects.filter(role=Role.ADMIN).count() == 1
    assert LabStaff.objects.count() == 3
    assert Patient.objects.count() == 5
    assert Test.objects.count() == 12
    assert TestPackage.objects.count() == 3
    assert TimeSlot.objects.count() == 14 * 4
