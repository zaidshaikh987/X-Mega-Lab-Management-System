"""Django admin registration for patient Feedback records."""

from django.contrib import admin

from feedback.models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """Admin configuration for Feedback entries."""

    list_display = ("id", "appointment", "rating", "created_at")
    list_filter = ("rating",)
    search_fields = ("appointment__patient__full_name", "comments")
