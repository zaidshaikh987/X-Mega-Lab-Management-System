"""URL routes for report upload, structured results, and authorized PDF download."""

from django.urls import path

from reports.views import ReportDownloadView, ReportStructuredPdfView, ReportUploadView

app_name = "reports"

urlpatterns = [
    path("<int:appointment_pk>/upload/", ReportUploadView.as_view(), name="upload"),
    path("<int:pk>/download/", ReportDownloadView.as_view(), name="download"),
    path("<int:pk>/summary-pdf/", ReportStructuredPdfView.as_view(), name="structured_pdf"),
]
