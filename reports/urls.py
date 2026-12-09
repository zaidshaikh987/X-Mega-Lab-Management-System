"""URL routes for report upload and authorized download."""

from django.urls import path

from reports.views import ReportDownloadView, ReportUploadView

app_name = "reports"

urlpatterns = [
    path("<int:appointment_pk>/upload/", ReportUploadView.as_view(), name="upload"),
    path("<int:pk>/download/", ReportDownloadView.as_view(), name="download"),
]
