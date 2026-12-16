"""Read queries for diagnostic tests and health packages."""

from django.db.models import Q, QuerySet
from django.shortcuts import get_object_or_404

from catalog.models import Test, TestPackage


def list_tests(
    query: str = "",
    category: str = "",
    sample_type: str = "",
    fasting: str = "",
    include_inactive: bool = False,
) -> QuerySet[Test]:
    """Return filtered diagnostic tests ordered by name."""
    qs = Test.objects.all()
    if not include_inactive:
        qs = qs.filter(is_active=True)
    if query:
        term = query.strip()
        qs = qs.filter(Q(name__icontains=term) | Q(category__icontains=term))
    if category:
        qs = qs.filter(category=category.strip())
    if sample_type:
        qs = qs.filter(sample_type=sample_type.strip())
    if fasting == "none":
        qs = qs.filter(fasting_required=False)
    return qs


def list_packages(
    query: str = "",
    category: str = "",
    sample_type: str = "",
    fasting: str = "",
    include_inactive: bool = False,
) -> QuerySet[TestPackage]:
    """Return filtered health packages with included tests prefetched."""
    qs = TestPackage.objects.prefetch_related("tests")
    if not include_inactive:
        qs = qs.filter(is_active=True)
    if query:
        term = query.strip()
        qs = qs.filter(
            Q(name__icontains=term)
            | Q(description__icontains=term)
            | Q(tests__name__icontains=term)
            | Q(tests__category__icontains=term)
        )
    if category:
        qs = qs.filter(tests__category=category.strip())
    if sample_type:
        qs = qs.filter(tests__sample_type=sample_type.strip())
    if fasting == "none":
        qs = qs.exclude(tests__fasting_required=True)
    return qs.distinct()


def list_categories() -> list[str]:
    """Return sorted distinct test categories for active tests."""
    return list(
        Test.objects.filter(is_active=True)
        .values_list("category", flat=True)
        .distinct()
        .order_by("category")
    )


def list_sample_types() -> list[str]:
    """Return sorted distinct sample types for active tests."""
    return list(
        Test.objects.filter(is_active=True)
        .values_list("sample_type", flat=True)
        .distinct()
        .order_by("sample_type")
    )


def get_test_or_404(pk: int, include_inactive: bool = False) -> Test:
    """Fetch a single test by primary key respecting visibility."""
    qs = Test.objects.all() if include_inactive else Test.objects.filter(is_active=True)
    return get_object_or_404(qs, pk=pk)


def get_package_or_404(pk: int, include_inactive: bool = False) -> TestPackage:
    """Fetch a single package by primary key with tests prefetched."""
    qs = (
        TestPackage.objects.prefetch_related("tests")
        if include_inactive
        else TestPackage.objects.filter(is_active=True).prefetch_related("tests")
    )
    return get_object_or_404(qs, pk=pk)
