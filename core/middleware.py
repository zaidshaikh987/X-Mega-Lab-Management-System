"""Middleware translating uncaught domain errors into friendly 400 pages."""

import logging

from django.shortcuts import render

from core.exceptions import AppError

logger = logging.getLogger(__name__)


class AppErrorMiddleware:
    """Catch unhandled AppError instances, log context, and render 400."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        """Process the request and return the downstream response."""
        return self.get_response(request)

    def process_exception(self, request, exception):
        """Render a styled 400 error page when a domain AppError bubbles up."""
        if not isinstance(exception, AppError):
            return None
        user_id = getattr(getattr(request, "user", None), "pk", None)
        logger.error(
            "Domain error on %s user_id=%s error=%s",
            request.path,
            user_id,
            str(exception),
        )
        return render(
            request,
            "errors/400.html",
            {"error_message": str(exception)},
            status=400,
        )
