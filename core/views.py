"""HTTP error views and lightweight health probe."""

from django.http import HttpResponse
from django.shortcuts import render


def health_check_view(request):
    """Return plain-text 200 readiness confirmation for deployment probes."""
    return HttpResponse("ok", content_type="text/plain")


def bad_request_view(request, exception=None):
    """Render styled 400 error page."""
    return render(
        request,
        "errors/400.html",
        {"error_message": "We could not process that request. Please check your details."},
        status=400,
    )


def permission_denied_view(request, exception=None):
    """Render styled 403 permission denied page."""
    return render(request, "errors/403.html", status=403)


def page_not_found_view(request, exception=None):
    """Render styled 404 page not found template."""
    return render(request, "errors/404.html", status=404)


def server_error_view(request):
    """Render styled 500 error page."""
    return render(request, "errors/500.html", status=500)
