"""Public home portal and catalog views with live filtering and drawer cart state."""

from decimal import Decimal

from django.apps import apps
from django.views.generic import TemplateView

from catalog.selectors import (
    get_package_or_404,
    get_test_or_404,
    list_categories,
    list_packages,
    list_sample_types,
    list_tests,
)
from core.choices import AppointmentStatus, Role
from core.utils import format_currency


def _is_admin_viewer(user) -> bool:
    """Return True when the authenticated user has admin catalog visibility."""
    return bool(
        user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == Role.ADMIN)
    )


def _fasting_hours_for_test(test) -> int:
    """Return required fasting hours or 0 when no fasting is needed."""
    if not test.fasting_required:
        return 0
    return test.fasting_hours or 8


def _fasting_hours_for_package(package) -> int:
    """Return maximum fasting duration across tests included in a package."""
    return max((_fasting_hours_for_test(item) for item in package.tests.all()), default=0)


def _session_cart_summary(request) -> dict:
    """Return selected item IDs, detailed drawer rows, fasting peak, and total."""
    empty = {
        "cart_test_ids": set(),
        "cart_package_ids": set(),
        "cart_items": [],
        "cart_max_fasting": 0,
        "cart_count": 0,
        "cart_total": "",
    }
    if not request.user.is_authenticated or getattr(request.user, "role", None) != Role.PATIENT:
        return empty
    raw = request.session.get("booking_cart", {})
    test_ids = [int(pk) for pk in raw.get("test_ids", [])]
    package_ids = [int(pk) for pk in raw.get("package_ids", [])]
    tests = list(list_tests().filter(pk__in=test_ids)) if test_ids else []
    packages = list(list_packages().filter(pk__in=package_ids)) if package_ids else []
    items = [
        {
            "kind": "test",
            "id": item.pk,
            "name": item.name,
            "price": item.formatted_price,
            "fasting_hours": _fasting_hours_for_test(item),
        }
        for item in tests
    ] + [
        {
            "kind": "package",
            "id": pkg.pk,
            "name": pkg.name,
            "price": pkg.formatted_price,
            "fasting_hours": _fasting_hours_for_package(pkg),
        }
        for pkg in packages
    ]
    total = sum((item.price for item in tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in packages), Decimal("0.00")
    )
    return {
        "cart_test_ids": {item.pk for item in tests},
        "cart_package_ids": {pkg.pk for pkg in packages},
        "cart_items": items,
        "cart_max_fasting": max((row["fasting_hours"] for row in items), default=0),
        "cart_count": len(items),
        "cart_total": format_currency(total),
    }


def _patient_home_highlights(user) -> dict:
    """Fetch upcoming appointment or ready report card context for logged-in patients."""
    if not user.is_authenticated or getattr(user, "role", None) != Role.PATIENT:
        return {"ready_appointment": None, "next_appointment": None}
    patient = getattr(user, "patient_profile", None)
    if patient is None or not apps.is_installed("booking"):
        return {"ready_appointment": None, "next_appointment": None}
    appointment_model = apps.get_model("booking", "Appointment")
    qs = appointment_model.objects.select_related("slot", "report", "assigned_staff__user").filter(
        patient=patient
    )
    ready = qs.filter(status=AppointmentStatus.REPORT_READY, report__isnull=False).first()
    active_statuses = (
        AppointmentStatus.BOOKED,
        AppointmentStatus.CONFIRMED,
        AppointmentStatus.SAMPLE_COLLECTED,
        AppointmentStatus.PROCESSING,
    )
    upcoming = qs.filter(status__in=active_statuses).order_by("slot__slot_date").first()
    return {"ready_appointment": ready, "next_appointment": upcoming}


class HomePortalView(TemplateView):
    """Intent-driven landing portal surfacing featured tests and patient next steps."""

    template_name = "home.html"

    def get_context_data(self, **kwargs):
        """Attach featured catalog cards, categories, and patient status highlights."""
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "featured_tests": list(list_tests()[:6]),
                "featured_packages": list(list_packages()[:3]),
                "categories": list_categories()[:5],
            }
        )
        context.update(_session_cart_summary(self.request))
        context.update(_patient_home_highlights(self.request.user))
        return context


class CatalogListView(TemplateView):
    """Public searchable and filterable listing of tests and health packages."""

    template_name = "catalog/list.html"
    partial_template_name = "catalog/_results_grid.html"

    def get_template_names(self):
        """Return partial results fragment for AJAX filter updates."""
        if self.request.headers.get("X-Requested-With") == "XMLHttpRequest":
            return [self.partial_template_name]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        """Populate filtered tests, packages, filter options, and patient cart state."""
        context = super().get_context_data(**kwargs)
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        sample_type = self.request.GET.get("sample_type", "").strip()
        fasting = self.request.GET.get("fasting", "").strip()
        include_inactive = _is_admin_viewer(self.request.user)
        context.update(
            {
                "tests": list_tests(query, category, sample_type, fasting, include_inactive),
                "packages": list_packages(query, category, sample_type, fasting, include_inactive),
                "categories": list_categories(),
                "sample_types": list_sample_types(),
                "query": query,
                "selected_category": category,
                "selected_sample_type": sample_type,
                "selected_fasting": fasting,
                "has_filters": bool(query or category or sample_type or fasting),
            }
        )
        context.update(_session_cart_summary(self.request))
        return context


class TestDetailView(TemplateView):
    """Display full diagnostic test specifications and preparation notes."""

    template_name = "catalog/test_detail.html"

    def get_context_data(self, **kwargs):
        """Load the requested active test (or inactive when admin)."""
        context = super().get_context_data(**kwargs)
        include_inactive = _is_admin_viewer(self.request.user)
        context["test"] = get_test_or_404(self.kwargs["pk"], include_inactive)
        return context


class PackageDetailView(TemplateView):
    """Display package pricing and included diagnostic tests."""

    template_name = "catalog/package_detail.html"

    def get_context_data(self, **kwargs):
        """Load the requested package and its included tests."""
        context = super().get_context_data(**kwargs)
        include_inactive = _is_admin_viewer(self.request.user)
        context["package"] = get_package_or_404(self.kwargs["pk"], include_inactive)
        return context
