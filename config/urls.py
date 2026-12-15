"""Root URL configuration and custom error handlers."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from core.views import health_check_view

handler400 = "core.views.bad_request_view"
handler403 = "core.views.permission_denied_view"
handler404 = "core.views.page_not_found_view"
handler500 = "core.views.server_error_view"

urlpatterns = [
    path("health/", health_check_view, name="health"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("catalog/", include("catalog.urls")),
    path("scheduling/", include("scheduling.urls")),
    path("booking/", include("booking.urls")),
    path("payments/", include("payments.urls")),
    path("staff/", include("booking.staff_urls")),
    path("reports/", include("reports.urls")),
    path("notifications/", include("notifications.urls")),
    path("feedback/", include("feedback.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("", TemplateView.as_view(template_name="home.html"), name="home"),
]
