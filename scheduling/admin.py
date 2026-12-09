"""Django admin registration for scheduling TimeSlot model."""

from django.contrib import admin

from scheduling.models import TimeSlot


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    """Admin configuration for TimeSlot entries."""

    list_display = ("slot_date", "start_time", "end_time", "max_bookings", "is_active")
    list_filter = ("is_active", "slot_date")
    ordering = ("slot_date", "start_time")
