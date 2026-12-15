"""Read queries for user and admin Email/SMS notification logs."""

from django.db.models import QuerySet

from core.choices import Role
from notifications.models import Notification


def list_notifications_for_user(user) -> QuerySet[Notification]:
    """Return user's own notifications, or all notifications for administrators."""
    qs = Notification.objects.select_related("user", "appointment").order_by("-sent_at", "-id")
    if user.is_superuser or getattr(user, "role", None) == Role.ADMIN:
        return qs
    return qs.filter(user=user)
