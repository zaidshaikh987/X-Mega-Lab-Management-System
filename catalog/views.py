"""Thin views for browsing the test catalog and managing items as admin."""

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from catalog.forms import TestForm, TestPackageForm
from catalog.selectors import (
    get_package_or_404,
    get_test_or_404,
    list_categories,
    list_packages,
    list_sample_types,
    list_tests,
)
from catalog.services import (
    PackagePayload,
    TestPayload,
    delete_package,
    delete_test,
    save_package,
    save_test,
)
from core.choices import Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin


def _is_admin_viewer(user) -> bool:
    """Return True when the authenticated user has admin catalog visibility."""
    return bool(
        user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == Role.ADMIN)
    )


def _test_payload_from_form(form: TestForm) -> TestPayload:
    """Build a TestPayload dataclass from validated form values."""
    cleaned = form.cleaned_data
    return TestPayload(
        name=cleaned["name"],
        category=cleaned["category"],
        sample_type=cleaned["sample_type"],
        fasting_required=cleaned["fasting_required"],
        fasting_hours=cleaned.get("fasting_hours"),
        report_time=cleaned["report_time"],
        price=cleaned["price"],
        preparation_notes=cleaned.get("preparation_notes", ""),
        is_active=cleaned["is_active"],
    )


def _package_payload_from_form(form: TestPackageForm) -> PackagePayload:
    """Build a PackagePayload dataclass from validated form values."""
    cleaned = form.cleaned_data
    return PackagePayload(
        name=cleaned["name"],
        description=cleaned.get("description", ""),
        price=cleaned["price"],
        is_active=cleaned["is_active"],
        tests=list(cleaned["tests"]),
    )


class CatalogListView(TemplateView):
    """Public searchable and filterable listing of tests and health packages."""

    template_name = "catalog/list.html"

    def get_context_data(self, **kwargs):
        """Populate filtered tests, packages, and filter options."""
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


class CatalogManageView(RoleRequiredMixin, TemplateView):
    """Admin catalog management list showing active and inactive items."""

    required_roles = (Role.ADMIN,)
    template_name = "catalog/manage.html"

    def get_context_data(self, **kwargs):
        """Load all tests and packages for admin management."""
        context = super().get_context_data(**kwargs)
        context["tests"] = list_tests(include_inactive=True)
        context["packages"] = list_packages(include_inactive=True)
        return context


class TestCreateView(RoleRequiredMixin, CreateView):
    """Allow an administrator to add a new diagnostic test."""

    required_roles = (Role.ADMIN,)
    form_class = TestForm
    template_name = "catalog/test_form.html"
    success_url = reverse_lazy("catalog:manage")

    def form_valid(self, form):
        """Persist new test through catalog service."""
        save_test(_test_payload_from_form(form))
        messages.success(self.request, "Test added to catalog.")
        return redirect(self.success_url)


class TestUpdateView(RoleRequiredMixin, UpdateView):
    """Allow an administrator to update an existing diagnostic test."""

    required_roles = (Role.ADMIN,)
    form_class = TestForm
    template_name = "catalog/test_form.html"
    success_url = reverse_lazy("catalog:manage")

    def get_object(self, queryset=None):
        """Fetch test through selector including inactive entries."""
        return get_test_or_404(self.kwargs["pk"], include_inactive=True)

    def form_valid(self, form):
        """Persist updated test through catalog service."""
        save_test(_test_payload_from_form(form), instance=self.object)
        messages.success(self.request, "Test updated.")
        return redirect(self.success_url)


class TestDeleteView(RoleRequiredMixin, DeleteView):
    """Allow an administrator to delete an unused diagnostic test."""

    required_roles = (Role.ADMIN,)
    template_name = "catalog/confirm_delete.html"
    success_url = reverse_lazy("catalog:manage")

    def get_object(self, queryset=None):
        """Fetch test through selector including inactive entries."""
        return get_test_or_404(self.kwargs["pk"], include_inactive=True)

    def form_valid(self, form):
        """Delete test safely or show protection guidance."""
        try:
            delete_test(self.object)
            messages.success(self.request, "Test removed from catalog.")
        except AppError as exc:
            messages.error(self.request, str(exc))
        return redirect(self.success_url)


class PackageCreateView(RoleRequiredMixin, CreateView):
    """Allow an administrator to create a new health package."""

    required_roles = (Role.ADMIN,)
    form_class = TestPackageForm
    template_name = "catalog/package_form.html"
    success_url = reverse_lazy("catalog:manage")

    def form_valid(self, form):
        """Persist new health package through catalog service."""
        save_package(_package_payload_from_form(form))
        messages.success(self.request, "Package added to catalog.")
        return redirect(self.success_url)


class PackageUpdateView(RoleRequiredMixin, UpdateView):
    """Allow an administrator to update an existing health package."""

    required_roles = (Role.ADMIN,)
    form_class = TestPackageForm
    template_name = "catalog/package_form.html"
    success_url = reverse_lazy("catalog:manage")

    def get_object(self, queryset=None):
        """Fetch package through selector including inactive entries."""
        return get_package_or_404(self.kwargs["pk"], include_inactive=True)

    def form_valid(self, form):
        """Persist package updates through catalog service."""
        save_package(_package_payload_from_form(form), instance=self.object)
        messages.success(self.request, "Package updated.")
        return redirect(self.success_url)


class PackageDeleteView(RoleRequiredMixin, DeleteView):
    """Allow an administrator to delete an unused health package."""

    required_roles = (Role.ADMIN,)
    template_name = "catalog/confirm_delete.html"
    success_url = reverse_lazy("catalog:manage")

    def get_object(self, queryset=None):
        """Fetch package through selector including inactive entries."""
        return get_package_or_404(self.kwargs["pk"], include_inactive=True)

    def form_valid(self, form):
        """Delete package safely or show protection guidance."""
        try:
            delete_package(self.object)
            messages.success(self.request, "Package removed from catalog.")
        except AppError as exc:
            messages.error(self.request, str(exc))
        return redirect(self.success_url)
