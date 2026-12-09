"""Write operations for managing catalog tests and health packages."""

import logging
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction
from django.db.models import ProtectedError

from catalog.models import Test, TestPackage
from core.exceptions import AppError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TestPayload:
    """Input attributes required to create or update a diagnostic test."""

    name: str
    category: str
    sample_type: str
    fasting_required: bool
    fasting_hours: int | None
    report_time: str
    price: Decimal
    preparation_notes: str
    is_active: bool


@dataclass(frozen=True)
class PackagePayload:
    """Input attributes required to create or update a health package."""

    name: str
    description: str
    price: Decimal
    is_active: bool
    tests: list[Test]


def save_test(payload: TestPayload, instance: Test | None = None) -> Test:
    """Create or update a diagnostic test inside an atomic transaction."""
    with transaction.atomic():
        target = instance or Test()
        target.name = payload.name.strip()
        target.category = payload.category.strip()
        target.sample_type = payload.sample_type.strip()
        target.fasting_required = payload.fasting_required
        target.fasting_hours = payload.fasting_hours if payload.fasting_required else None
        target.report_time = payload.report_time.strip()
        target.price = payload.price
        target.preparation_notes = payload.preparation_notes.strip()
        target.is_active = payload.is_active
        target.full_clean()
        target.save()
        logger.info("Catalog test saved test_id=%s", target.pk)
        return target


def delete_test(test: Test) -> None:
    """Delete a test if unreferenced by appointments."""
    try:
        with transaction.atomic():
            test_id = test.pk
            test.delete()
            logger.info("Catalog test deleted test_id=%s", test_id)
    except ProtectedError as exc:
        raise AppError(
            "This test is linked to existing appointments. Deactivate it instead."
        ) from exc


def save_package(payload: PackagePayload, instance: TestPackage | None = None) -> TestPackage:
    """Create or update a health package and its linked tests atomically."""
    with transaction.atomic():
        target = instance or TestPackage()
        target.name = payload.name.strip()
        target.description = payload.description.strip()
        target.price = payload.price
        target.is_active = payload.is_active
        target.full_clean()
        target.save()
        target.tests.set(payload.tests)
        logger.info("Catalog package saved package_id=%s", target.pk)
        return target


def delete_package(package: TestPackage) -> None:
    """Delete a package if unreferenced by appointments."""
    try:
        with transaction.atomic():
            package_id = package.pk
            package.delete()
            logger.info("Catalog package deleted package_id=%s", package_id)
    except ProtectedError as exc:
        raise AppError(
            "This package is linked to existing appointments. Deactivate it instead."
        ) from exc
