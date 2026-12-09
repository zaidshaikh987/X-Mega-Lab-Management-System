"""Django admin registration for catalog models."""

from django.contrib import admin

from catalog.models import Test, TestPackage


@admin.register(Test)
class TestAdmin(admin.ModelAdmin):
    """Admin configuration for Test catalog entries."""

    list_display = ("name", "category", "sample_type", "price", "fasting_required", "is_active")
    list_filter = ("category", "sample_type", "fasting_required", "is_active")
    search_fields = ("name", "category", "sample_type")


@admin.register(TestPackage)
class TestPackageAdmin(admin.ModelAdmin):
    """Admin configuration for TestPackage bundles."""

    list_display = ("name", "price", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    filter_horizontal = ("tests",)
