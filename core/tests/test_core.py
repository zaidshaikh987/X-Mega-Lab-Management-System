"""Unit tests for core choices, exceptions, validators, mixins, and middleware."""

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from core.choices import (
    AppointmentStatus,
    CollectionType,
    Gender,
    PaymentMode,
    PaymentStatus,
    Role,
)
from core.exceptions import (
    AppError,
    DuplicateBooking,
    InvalidTransition,
    PaymentMismatch,
    ReportNotAllowed,
    SlotUnavailable,
)
from core.middleware import AppErrorMiddleware
from core.mixins import RedirectAuthenticatedMixin, RoleRequiredMixin
from core.utils import format_currency
from core.validators import validate_mobile
from core.views import (
    bad_request_view,
    page_not_found_view,
    permission_denied_view,
    server_error_view,
)


def test_exception_hierarchy():
    """Verify domain exceptions inherit from AppError."""
    for exc_cls in (
        SlotUnavailable,
        InvalidTransition,
        PaymentMismatch,
        ReportNotAllowed,
        DuplicateBooking,
    ):
        err = exc_cls("boom")
        assert isinstance(err, AppError)
        assert str(err) == "boom"


def test_choices_enums():
    """Verify domain enum values match SRS specifications."""
    assert set(Role.values) == {"PATIENT", "STAFF", "ADMIN"}
    assert set(CollectionType.values) == {"LAB_VISIT", "HOME_COLLECTION"}
    assert set(AppointmentStatus.values) == {
        "BOOKED",
        "CONFIRMED",
        "SAMPLE_COLLECTED",
        "PROCESSING",
        "REPORT_READY",
        "COMPLETED",
        "CANCELLED",
    }
    assert set(PaymentMode.values) == {"ONLINE_DEMO", "PAY_AT_LAB"}
    assert set(PaymentStatus.values) == {"PENDING", "PAID", "FAILED", "REFUNDED"}
    assert set(Gender.values) == {"MALE", "FEMALE", "OTHER"}


@pytest.mark.parametrize("mobile", ["9876543210", "+919876543210", "6123456789"])
def test_validate_mobile_accepts_valid_numbers(mobile):
    """Accept valid 10-digit and country-prefixed mobile numbers."""
    validate_mobile(mobile)


@pytest.mark.parametrize("mobile", ["", "12345", "abcdefghij", "0000000000", "98765432101234567"])
def test_validate_mobile_rejects_invalid_numbers(mobile):
    """Reject malformed or short mobile numbers."""
    with pytest.raises(ValidationError):
        validate_mobile(mobile)


def test_format_currency():
    """Format valid decimals and fall back safely on invalid input."""
    assert format_currency("350") == "350.00 INR"
    assert format_currency(1250.5) == "1,250.50 INR"
    assert format_currency("bad") == "0.00 INR"


@override_settings(DEBUG=False)
def test_app_error_middleware_renders_400(db):
    """Translate uncaught AppError into styled 400 page without traceback."""
    factory = RequestFactory()
    request = factory.get("/broken/")
    request.user = AnonymousUser()
    middleware = AppErrorMiddleware(lambda _req: HttpResponse("ok"))
    response = middleware.process_exception(
        request,
        SlotUnavailable("That time slot just filled up. Pick another."),
    )
    assert response is not None
    assert response.status_code == 400
    assert b"That time slot just filled up" in response.content
    assert b"Traceback" not in response.content


def test_app_error_middleware_ignores_non_app_error():
    """Allow non-AppError exceptions to propagate untouched."""
    factory = RequestFactory()
    request = factory.get("/other/")
    middleware = AppErrorMiddleware(lambda _req: HttpResponse("ok"))
    assert middleware.process_exception(request, ValueError("not app error")) is None
    response = middleware(request)
    assert response.status_code == 200


def test_role_required_mixin_boundaries():
    """Enforce authentication, role match, and superuser override."""

    class DummyUser:
        """Minimal user stub for dispatch tests."""

        def __init__(self, authenticated=True, superuser=False, role=Role.PATIENT):
            self.is_authenticated = authenticated
            self.is_superuser = superuser
            self.role = role

    class BaseEndpoint:
        """Minimal view endpoint stub."""

        def dispatch(self, _request, *_args, **_kwargs):
            """Return ok response."""
            return HttpResponse("allowed")

    class ProtectedView(RoleRequiredMixin, BaseEndpoint):
        """Sample staff-protected view."""

        required_roles = (Role.STAFF,)

    factory = RequestFactory()

    anon_req = factory.get("/staff/")
    anon_req.user = DummyUser(authenticated=False)
    view = ProtectedView()
    view.request = anon_req
    assert view.dispatch(anon_req).status_code == 302

    patient_req = factory.get("/staff/")
    patient_req.user = DummyUser(authenticated=True, role=Role.PATIENT)
    view.request = patient_req
    with pytest.raises(PermissionDenied):
        view.dispatch(patient_req)

    staff_req = factory.get("/staff/")
    staff_req.user = DummyUser(authenticated=True, role=Role.STAFF)
    view.request = staff_req
    assert view.dispatch(staff_req).status_code == 200

    su_req = factory.get("/staff/")
    su_req.user = DummyUser(authenticated=True, superuser=True, role=Role.PATIENT)
    view.request = su_req
    assert view.dispatch(su_req).status_code == 200


def test_redirect_authenticated_mixin():
    """Redirect signed-in users away from guest-only views."""

    class DummyUser:
        """Minimal auth stub."""

        def __init__(self, authenticated):
            self.is_authenticated = authenticated

    class BaseEndpoint:
        """Minimal guest endpoint stub."""

        def dispatch(self, _request, *_args, **_kwargs):
            """Return guest view response."""
            return HttpResponse("guest")

    class GuestView(RedirectAuthenticatedMixin, BaseEndpoint):
        """Sample guest-only view."""

    factory = RequestFactory()
    auth_req = factory.get("/login/")
    auth_req.user = DummyUser(True)
    assert GuestView().dispatch(auth_req).status_code == 302

    anon_req = factory.get("/login/")
    anon_req.user = DummyUser(False)
    assert GuestView().dispatch(anon_req).status_code == 200


@pytest.mark.django_db
def test_error_views_and_home(client):
    """Render all custom error pages and home route cleanly."""
    factory = RequestFactory()
    request = factory.get("/missing/")
    assert bad_request_view(request).status_code == 400
    assert permission_denied_view(request).status_code == 403
    assert page_not_found_view(request).status_code == 404
    assert server_error_view(request).status_code == 500
    assert client.get("/").status_code == 200
    health_resp = client.get("/health/")
    assert health_resp.status_code == 200
    assert health_resp.content == b"ok"
