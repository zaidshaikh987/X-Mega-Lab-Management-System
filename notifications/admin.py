"""Django admin registration for Notification records."""

from django.contrib import admin

from notifications.models import Notification


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin configuration for Notification logs."""

    list_display = ("id", "user", "kind", "status", "sent_at")
    list_filter = ("kind", "status")
    search_fields = ("user__email", "message")
    readonly_fields = ("user", "kind", "message", "status", "sent_at")
