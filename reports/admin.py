"""Django admin registration for diagnostic Report records."""

from django.contrib import admin

from reports.models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """Admin configuration for Report files."""

    list_display = ("id", "appointment", "uploaded_by", "uploaded_at", "updated_at")
    search_fields = ("appointment__patient__full_name",)
    readonly_fields = ("uploaded_at", "updated_at")
