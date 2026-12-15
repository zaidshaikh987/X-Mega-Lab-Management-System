"""URL patterns for notification center and reminder dispatch."""

from django.urls import path

from notifications.views import NotificationListView, SendUpcomingRemindersView

app_name = "notifications"

urlpatterns = [
    path("", NotificationListView.as_view(), name="list"),
    path("send-reminders/", SendUpcomingRemindersView.as_view(), name="send_reminders"),
]
