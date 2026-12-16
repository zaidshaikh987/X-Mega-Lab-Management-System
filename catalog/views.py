"""Public catalog views with live filtering and patient session cart state."""

from decimal import Decimal

from django.views.generic import TemplateView

from catalog.selectors import (
    get_package_or_404,
    get_test_or_404,
    list_categories,
    list_packages,
    list_sample_types,
    list_tests,
)
from core.choices import Role
from core.utils import format_currency


def _is_admin_viewer(user) -> bool:
    """Return True when the authenticated user has admin catalog visibility."""
    return bool(
        user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == Role.ADMIN)
    )


def _session_cart_summary(request) -> dict:
    """Return selected item IDs, count, and formatted total for signed-in patients."""
    if not request.user.is_authenticated or getattr(request.user, "role", None) != Role.PATIENT:
        return {
            "cart_test_ids": set(),
            "cart_package_ids": set(),
            "cart_count": 0,
            "cart_total": "",
        }
    raw = request.session.get("booking_cart", {})
    test_ids = [int(pk) for pk in raw.get("test_ids", [])]
    package_ids = [int(pk) for pk in raw.get("package_ids", [])]
    selected_tests = list(list_tests().filter(pk__in=test_ids)) if test_ids else []
    selected_pkgs = list(list_packages().filter(pk__in=package_ids)) if package_ids else []
    total = sum((item.price for item in selected_tests), Decimal("0.00")) + sum(
        (pkg.price for pkg in selected_pkgs), Decimal("0.00")
    )
    return {
        "cart_test_ids": {item.pk for item in selected_tests},
        "cart_package_ids": {pkg.pk for pkg in selected_pkgs},
        "cart_count": len(selected_tests) + len(selected_pkgs),
        "cart_total": format_currency(total),
    }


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
        include_inactive = _is_admin_viewer(self.request.user)
        context.update(
            {
                "tests": list_tests(query, category, sample_type, include_inactive),
                "packages": list_packages(query, category, sample_type, include_inactive),
                "categories": list_categories(),
                "sample_types": list_sample_types(),
                "query": query,
                "selected_category": category,
                "selected_sample_type": sample_type,
                "has_filters": bool(query or category or sample_type),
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
