"""Django admin registration for Payment records."""

from django.contrib import admin

from payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    """Admin configuration for Payment records."""

    list_display = ("id", "appointment", "amount", "mode", "status", "paid_at", "created_at")
    list_filter = ("status", "mode")
    search_fields = ("appointment__patient__full_name", "idempotency_key")
    readonly_fields = ("idempotency_key", "paid_at", "created_at")
