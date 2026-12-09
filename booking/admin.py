"""Django admin registration for booking models."""

from django.contrib import admin

from booking.models import Appointment, AppointmentItem


class AppointmentItemInline(admin.TabularInline):
    """Inline view of snapshotted items on an appointment."""

    model = AppointmentItem
    extra = 0
    readonly_fields = ("test", "package", "unit_price")


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    """Admin configuration for Appointment records."""

    list_display = (
        "id",
        "patient",
        "slot",
        "collection_type",
        "status",
        "total_amount",
        "booked_at",
    )
    list_filter = ("status", "collection_type")
    search_fields = ("patient__full_name", "patient__user__email")
    inlines = [AppointmentItemInline]
