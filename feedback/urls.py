"""URL patterns for patient feedback."""

from django.urls import path

from feedback.views import FeedbackCreateView

app_name = "feedback"

urlpatterns = [
    path("<int:appointment_pk>/new/", FeedbackCreateView.as_view(), name="create"),
]
