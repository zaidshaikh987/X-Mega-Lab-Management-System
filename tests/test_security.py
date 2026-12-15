"""T-7 Security sweep covering every named URL, CSRF checks, and secret log hygiene."""

import logging
from decimal import Decimal

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from core.choices import AppointmentStatus, Gender, PaymentMode
from payments.models import Payment
from reports.models import Report
from tests.factories import (
    AppointmentFactory,
    PatientFactory,
    TestPackageFactory,
)


def _collect_named_urls(patterns, prefix=""):
    """Collect every non-admin named URL pattern from the root resolver."""
    names = set()
    for entry in patterns:
        if isinstance(entry, URLResolver):
            ns = f"{prefix}{entry.namespace}:" if entry.namespace else prefix
            if ns.startswith("admin:"):
                continue
            names.update(_collect_named_urls(entry.url_patterns, ns))
        elif isinstance(entry, URLPattern) and entry.name:
            names.add(f"{prefix}{entry.name}")
    return names


POLICY_EXPECTATIONS = {
    "public": [("anon", (200,)), ("patient", (200,))],
    "guest": [("anon", (200,)), ("patient", (302,))],
    "auth_post": [("patient", (302,))],
    "any_auth": [("anon", (302,)), ("patient", (200,)), ("staff", (200,)), ("admin", (200,))],
    "patient": [("anon", (302,)), ("staff", (403,)), ("patient", (200,))],
    "patient_post": [("anon", (302,)), ("staff", (403,)), ("patient", (302,))],
    "patient_redirect_or_200": [("anon", (302,)), ("staff", (403,)), ("patient", (200, 302))],
    "patient_owner": [("anon", (302,)), ("other", (403,)), ("staff", (403,)), ("patient", (200,))],
    "owner_or_admin": [
        ("anon", (302,)),
        ("other", (403,)),
        ("staff", (403,)),
        ("patient", (200,)),
        ("admin", (200,)),
    ],
    "owner_or_staff": [
        ("anon", (302,)),
        ("other", (403,)),
        ("patient", (200,)),
        ("staff", (200,)),
    ],
    "owner_or_staff_post": [("anon", (302,)), ("other", (403,)), ("patient", (302,))],
    "staff_or_admin": [
        ("anon", (302,)),
        ("patient", (403,)),
        ("staff", (200,)),
        ("admin", (200,)),
    ],
    "staff_or_admin_post": [("anon", (302,)), ("patient", (403,)), ("staff", (302,))],
    "admin": [("anon", (302,)), ("patient", (403,)), ("staff", (403,)), ("admin", (200,))],
    "admin_post": [("anon", (302,)), ("patient", (403,)), ("staff", (403,)), ("admin", (302,))],
}

ROUTE_MATRIX = [
    ("health", "GET", "public", None),
    ("home", "GET", "public", None),
    ("accounts:register", "GET", "guest", None),
    ("accounts:login", "GET", "guest", None),
    ("accounts:logout", "POST", "auth_post", None),
    ("accounts:profile", "GET", "any_auth", None),
    ("accounts:patient_edit", "GET", "patient_owner", "patient"),
    ("accounts:history", "GET", "patient", None),
    ("catalog:list", "GET", "public", None),
    ("catalog:test_detail", "GET", "public", "test"),
    ("catalog:package_detail", "GET", "public", "package"),
    ("catalog:manage", "GET", "admin", None),
    ("catalog:test_create", "GET", "admin", None),
    ("catalog:test_update", "GET", "admin", "test"),
    ("catalog:test_delete", "GET", "admin", "test"),
    ("catalog:package_create", "GET", "admin", None),
    ("catalog:package_update", "GET", "admin", "package"),
    ("catalog:package_delete", "GET", "admin", "package"),
    ("scheduling:manage", "GET", "admin", None),
    ("scheduling:slot_create", "GET", "admin", None),
    ("scheduling:slot_update", "GET", "admin", "slot"),
    ("scheduling:slot_delete", "GET", "admin", "slot"),
    ("booking:step1", "GET", "patient", None),
    ("booking:cart_add", "POST", "patient_post", None),
    ("booking:step2", "GET", "patient_redirect_or_200", None),
    ("booking:step3", "GET", "patient_redirect_or_200", None),
    ("booking:track", "GET", "owner_or_staff", "tracking_token"),
    ("booking:detail", "GET", "owner_or_staff", "appointment"),
    ("booking:cancel", "POST", "owner_or_staff_post", "appointment"),
    ("payments:history", "GET", "patient", None),
    ("payments:checkout", "GET", "owner_or_admin", "appointment"),
    ("payments:receipt", "GET", "owner_or_staff", "appointment"),
    ("payments:receipt_pdf", "GET", "owner_or_staff", "appointment"),
    ("staff:queue", "GET", "staff_or_admin", None),
    ("staff:scan", "GET", "staff_or_admin", None),
    ("staff:confirm", "POST", "staff_or_admin_post", "appointment"),
    ("staff:collect_sample", "POST", "staff_or_admin_post", "appointment"),
    ("staff:start_processing", "POST", "staff_or_admin_post", "appointment"),
    ("staff:complete", "POST", "staff_or_admin_post", "appointment"),
    ("staff:reschedule", "GET", "staff_or_admin", "appointment"),
    ("staff:assign_home_collection", "GET", "staff_or_admin", "appointment"),
    ("staff:settle_payment", "POST", "staff_or_admin_post", "paid_appointment"),
    ("reports:upload", "GET", "staff_or_admin", "appointment"),
    ("reports:download", "GET", "owner_or_staff", "report"),
    ("reports:structured_pdf", "GET", "owner_or_staff", "report"),
    ("notifications:list", "GET", "any_auth", None),
    ("notifications:send_reminders", "POST", "staff_or_admin_post", None),
    ("feedback:create", "GET", "patient_owner", "appointment"),
    ("dashboard:index", "GET", "admin", None),
    ("dashboard:revenue_export", "GET", "admin", None),
    ("dashboard:patients", "GET", "admin", None),
    ("dashboard:toggle_patient_active", "POST", "admin_post", "patient"),
    ("dashboard:staff", "GET", "admin", None),
    ("dashboard:staff_create", "GET", "admin", None),
    ("dashboard:toggle_staff_active", "POST", "admin_post", "staff"),
    ("dashboard:payments", "GET", "admin", None),
]


def test_security_matrix_covers_every_named_url():
    """Ensure no URL in config.urls is missing from the T-7 security matrix."""
    discovered = _collect_named_urls(get_resolver().url_patterns)
    covered = {row[0] for row in ROUTE_MATRIX}
    assert discovered == covered


def _login_client(user=None) -> Client:
    """Build a test client optionally authenticated as user."""
    cli = Client()
    if user is not None:
        cli.force_login(user)
    return cli


@pytest.mark.security
@pytest.mark.django_db
@pytest.mark.parametrize(("url_name", "method", "policy", "arg_kind"), ROUTE_MATRIX)
def test_url_permission_boundaries(
    settings,
    tmp_path,
    patient,
    staff,
    admin_user,
    sample_test,
    future_slot,
    url_name,
    method,
    policy,
    arg_kind,
):
    """T-7: Verify anonymous, wrong-role, and owner responses for every named URL."""
    settings.MEDIA_ROOT = tmp_path
    pkg = TestPackageFactory()
    pkg.tests.add(sample_test)
    appt = AppointmentFactory(
        patient=patient,
        slot=future_slot,
        status=AppointmentStatus.PROCESSING,
        total_amount=Decimal("350.00"),
    )
    Payment.objects.create(
        appointment=appt,
        amount=Decimal("350.00"),
        mode=PaymentMode.PAY_AT_LAB,
        idempotency_key=f"sec-{appt.pk}",
    )
    report = Report.objects.create(
        appointment=appt,
        file=SimpleUploadedFile("r.pdf", b"%PDF-1.4 sec", content_type="application/pdf"),
        uploaded_by=staff.user,
    )
    other_patient = PatientFactory()

    appt_kwarg = (
        {"appointment_pk": appt.pk}
        if url_name.startswith(("payments:", "reports:", "feedback:"))
        else {"pk": appt.pk}
    )
    kwargs_map = {
        None: {},
        "patient": {"pk": patient.pk},
        "staff": {"pk": staff.pk},
        "test": {"pk": sample_test.pk},
        "package": {"pk": pkg.pk},
        "slot": {"pk": future_slot.pk},
        "appointment": appt_kwarg,
        "paid_appointment": {"pk": appt.pk},
        "tracking_token": {"token": appt.tracking_token},
        "report": {"pk": report.pk},
    }
    url = reverse(url_name, kwargs=kwargs_map[arg_kind])
    clients = {
        "anon": _login_client(),
        "patient": _login_client(patient.user),
        "other": _login_client(other_patient.user),
        "staff": _login_client(staff.user),
        "admin": _login_client(admin_user),
    }

    for actor, expected_codes in POLICY_EXPECTATIONS[policy]:
        resp = clients[actor].get(url) if method == "GET" else clients[actor].post(url, {})
        assert resp.status_code in expected_codes, f"{url_name} as {actor} -> {resp.status_code}"


@pytest.mark.security
@pytest.mark.django_db
def test_csrf_missing_returns_403_and_passwords_never_logged(caplog):
    """T-7: Missing CSRF token returns 403 and raw passwords never appear in logs."""
    secret_pw = "UniqueSecretPass99!"
    csrf_client = Client(enforce_csrf_checks=True)
    resp = csrf_client.post(
        reverse("accounts:login"),
        {"username": "nobody@example.test", "password": secret_pw},
    )
    assert resp.status_code == 403

    caplog.set_level(logging.DEBUG)
    normal_client = Client()
    normal_client.post(
        reverse("accounts:register"),
        {
            "full_name": "Safe Logger",
            "email": "safelog@example.test",
            "mobile": "9812345670",
            "gender": Gender.OTHER,
            "address": "",
            "password1": secret_pw,
            "password2": secret_pw,
        },
    )
    normal_client.logout()
    normal_client.post(
        reverse("accounts:login"),
        {"username": "safelog@example.test", "password": secret_pw},
    )
    assert secret_pw not in caplog.text


@pytest.mark.security
@pytest.mark.django_db
def test_adversarial_inputs_media_isolation_and_no_cache_headers(
    client, patient_client, patient, future_slot, sample_test
):
    """6.3, 6.5, 6.12, 6.13, 6.14: Verify media block, server price, XSS/SQLi safety, and no-store."""
    # 6.3 Direct media URL never leaks files
    assert client.get("/media/reports/2026/12/secret.pdf").status_code == 404

    # 6.5 Tampered total_amount in wizard POST is ignored
    patient_client.post(reverse("booking:step1"), {"test_ids": [sample_test.pk]})
    patient_client.post(
        reverse("booking:step2"),
        {"slot": future_slot.pk, "collection_type": "LAB_VISIT"},
    )
    patient_client.post(reverse("booking:step3"), {"total_amount": "1.00"})
    booked = patient.appointments.first()
    assert booked.total_amount == Decimal(sample_test.price)

    # 6.12 & 6.13 XSS escaped and SQL-like query handled safely
    xss_resp = client.get(reverse("catalog:list"), {"q": "<script>alert(1)</script>"})
    assert xss_resp.status_code == 200
    assert b"<script>alert(1)</script>" not in xss_resp.content
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in xss_resp.content

    sqli_resp = client.get(reverse("catalog:list"), {"q": "CBC' OR '1'='1"})
    assert sqli_resp.status_code == 200

    # 6.14 Protected endpoints return no-store cache headers
    profile_resp = patient_client.get(reverse("accounts:profile"))
    assert "no-store" in profile_resp.headers.get("Cache-Control", "")
    history_resp = patient_client.get(reverse("accounts:history"))
    assert "no-store" in history_resp.headers.get("Cache-Control", "")
