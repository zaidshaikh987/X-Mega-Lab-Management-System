"""Tests verifying seed_demo creates expected records, is idempotent, and holds no static secret."""

import pytest
from django.core.management import call_command

from accounts.models import LabStaff, Patient, User
from catalog.models import Test, TestPackage
from core.choices import Role
from core.management.commands import seed_demo as seed_module
from scheduling.models import TimeSlot


@pytest.mark.django_db
def test_seed_demo_is_idempotent(settings, tmp_path):
    """Calling seed_demo twice yields exact SRS seed counts without duplicates."""
    settings.MEDIA_ROOT = tmp_path
    call_command("seed_demo")
    call_command("seed_demo")

    assert User.objects.filter(role=Role.ADMIN).count() == 1
    assert LabStaff.objects.count() == 3
    assert Patient.objects.count() == 5
    assert Test.objects.count() == 12
    assert TestPackage.objects.count() == 3
    assert TimeSlot.objects.count() == 14 * 4


@pytest.mark.django_db
def test_seed_demo_has_no_static_password_constant_and_accepts_env(monkeypatch, settings, tmp_path):
    """Ensure seed_demo exposes no committed password constant and reads env or flags."""
    settings.MEDIA_ROOT = tmp_path
    assert not hasattr(seed_module, "DEMO_PASSWORD")
    monkeypatch.setenv("SEED_DEMO_PASSWORD", "RuntimeEnvSecret9")
    call_command("seed_demo")

    admin_user = User.objects.get(username="admin@citylab.test")
    assert admin_user.check_password("RuntimeEnvSecret9")
