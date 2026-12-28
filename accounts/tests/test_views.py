"""View and permission tests covering T-3.1 Patient Management."""

import pytest
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from accounts.models import LabStaff, Patient, User
from core.choices import Gender, Role
from tests.factories import PatientFactory


@pytest.mark.django_db
def test_registration_creates_patient_and_rejects_duplicates(client):
    """T-3.1.1 & T-3.1.2: Register patient and reject duplicate email, mobile, weak password."""
    url = reverse("accounts:register")
    assert client.get(url).status_code == 200

    # Weak password rejected
    weak_resp = client.post(
        url,
        {
            "full_name": "Meera Nair",
            "email": "meera@example.test",
            "mobile": "9811122233",
            "gender": Gender.FEMALE,
            "address": "10 Park Street",
            "password1": "123456",
            "password2": "123456",
        },
    )
    assert weak_resp.status_code == 200
    assert not User.objects.filter(email="meera@example.test").exists()

    # Valid registration succeeds
    ok_resp = client.post(
        url,
        {
            "full_name": "Meera Nair",
            "email": "meera@example.test",
            "mobile": "9811122233",
            "gender": Gender.FEMALE,
            "address": "10 Park Street",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert ok_resp.status_code == 302
    user = User.objects.get(email="meera@example.test")
    assert user.role == Role.PATIENT
    assert user.password != "CorrectHorse9Battery"
    assert Patient.objects.filter(user=user).exists()

    # Duplicate email and mobile rejected with field errors
    client.logout()
    dup_resp = client.post(
        url,
        {
            "full_name": "Duplicate",
            "email": "meera@example.test",
            "mobile": "9811122233",
            "gender": Gender.FEMALE,
            "address": "10 Park Street",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert dup_resp.status_code == 200
    assert "email" in dup_resp.context["form"].errors
    assert "mobile" in dup_resp.context["form"].errors


@pytest.mark.django_db
def test_login_logout_and_throttling(client, patient):
    """Verify login, logout, and 5-attempt login lockout."""
    cache.clear()
    login_url = reverse("accounts:login")
    for _ in range(5):
        resp = client.post(
            login_url,
            {"username": patient.user.email, "password": "WrongPassword99"},
        )
        assert resp.status_code == 200

    # 6th attempt even with valid password is throttled
    blocked = client.post(
        login_url,
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert blocked.status_code == 200
    assert b"Too many failed login attempts" in blocked.content

    cache.clear()
    ok = client.post(
        login_url,
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert ok.status_code == 302
    assert client.post(reverse("accounts:logout")).status_code == 302


@pytest.mark.django_db
def test_authenticated_user_redirected_from_guest_auth_routes(patient_client):
    """Redirect already signed-in users away from login and register."""
    assert patient_client.get(reverse("accounts:login")).status_code == 302
    assert patient_client.get(reverse("accounts:register")).status_code == 302


@pytest.mark.django_db
def test_profile_edit_owner_succeeds_other_patient_403(patient_client, patient, staff_client):
    """T-3.1.3: Owner edits own profile; another patient gets 403."""
    other_patient = PatientFactory()
    own_url = reverse("accounts:patient_edit", kwargs={"pk": patient.pk})
    other_url = reverse("accounts:patient_edit", kwargs={"pk": other_patient.pk})

    assert patient_client.get(reverse("accounts:profile")).status_code == 200
    resp = patient_client.post(
        own_url,
        {
            "full_name": "Asha Updated",
            "mobile": patient.user.mobile,
            "gender": Gender.FEMALE,
            "address": "New Address",
        },
    )
    assert resp.status_code == 302
    patient.refresh_from_db()
    assert patient.full_name == "Asha Updated"

    assert patient_client.get(other_url).status_code == 403
    assert patient_client.post(other_url, {"full_name": "Hack"}).status_code == 403
    assert staff_client.get(own_url).status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize(
    "url_name",
    ["accounts:profile", "accounts:history"],
)
def test_anonymous_redirects_to_login_with_next(client, url_name):
    """T-3.1.5: Anonymous access to protected /accounts/ routes redirects with ?next=."""
    target = reverse(url_name)
    resp = client.get(target)
    assert resp.status_code == 302
    assert f"?next={target}" in resp["Location"]


@pytest.mark.django_db
def test_anonymous_patient_edit_redirects_with_next(client, patient):
    """T-3.1.5: Anonymous access to patient edit redirects with ?next=."""
    target = reverse("accounts:patient_edit", kwargs={"pk": patient.pk})
    resp = client.get(target)
    assert resp.status_code == 302
    assert f"?next={target}" in resp["Location"]


@pytest.mark.django_db
def test_patient_history_view_access(patient_client, patient, staff_client, future_slot):
    """T-3.1.4: Patient history lists only own appointments, newest first."""
    from datetime import timedelta

    from django.utils import timezone

    from tests.factories import AppointmentFactory

    older = AppointmentFactory(patient=patient, slot=future_slot)
    newer = AppointmentFactory(patient=patient, slot=future_slot)
    older.booked_at = timezone.now() - timedelta(days=1)
    older.save(update_fields=["booked_at"])
    other_patient = PatientFactory()
    other_appt = AppointmentFactory(patient=other_patient, slot=future_slot)

    url = reverse("accounts:history")
    resp = patient_client.get(url)
    assert resp.status_code == 200
    listed = list(resp.context["appointments"])
    assert listed == [newer, older]
    assert other_appt not in listed
    assert staff_client.get(url).status_code == 403


@pytest.mark.django_db
def test_login_deactivated_user_and_next_redirect(client, patient):
    """Deactivated users cannot log in; valid login respects safe ?next=."""
    patient.user.is_active = False
    patient.user.save(update_fields=["is_active"])
    resp = client.post(
        reverse("accounts:login"),
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert resp.status_code == 200
    assert b"deactivated" in resp.content

    patient.user.is_active = True
    patient.user.save(update_fields=["is_active"])
    next_url = reverse("accounts:profile")
    ok = client.post(
        f"{reverse('accounts:login')}?next={next_url}",
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert ok.status_code == 302
    assert ok["Location"] == next_url


@pytest.mark.django_db
def test_mismatched_passwords_and_duplicate_profile_mobile(client, patient_client, patient):
    """Form validation rejects mismatched passwords and colliding mobile edits."""
    mismatch = client.post(
        reverse("accounts:register"),
        {
            "full_name": "Test User",
            "email": "mismatch@example.test",
            "mobile": "9822233344",
            "gender": Gender.OTHER,
            "password1": "CorrectHorse9Battery",
            "password2": "DifferentPassword99",
        },
    )
    assert mismatch.status_code == 200
    assert "password2" in mismatch.context["form"].errors

    other = PatientFactory()
    dup_mobile = patient_client.post(
        reverse("accounts:patient_edit", kwargs={"pk": patient.pk}),
        {
            "full_name": "Asha Menon",
            "mobile": other.user.mobile,
            "gender": Gender.FEMALE,
            "address": "12 Hill Road",
        },
    )
    assert dup_mobile.status_code == 200
    assert "mobile" in dup_mobile.context["form"].errors


@pytest.mark.django_db
def test_login_routes_each_role_to_its_home_workspace(client, patient, staff, admin_user):
    """Redirect staff to /staff/, admins to /dashboard/, and patients to home."""
    cache.clear()
    login_url = reverse("accounts:login")

    staff_resp = client.post(
        login_url,
        {"username": staff.user.email, "password": "CorrectHorse9Battery"},
    )
    assert staff_resp.status_code == 302
    assert staff_resp["Location"] == reverse("staff:queue")
    client.logout()

    admin_resp = client.post(
        login_url,
        {"username": admin_user.email, "password": "CorrectHorse9Battery"},
    )
    assert admin_resp.status_code == 302
    assert admin_resp["Location"] == reverse("dashboard:index")
    client.logout()

    pat_resp = client.post(
        login_url,
        {"username": patient.user.email, "password": "CorrectHorse9Battery"},
    )
    assert pat_resp.status_code == 302
    assert pat_resp["Location"] == reverse("home")


@pytest.mark.django_db
def test_staff_registration_flow(client):
    """Allow registering as Lab Staff with designation and redirect to staff queue."""
    url = reverse("accounts:register")
    missing_designation = client.post(
        url,
        {
            "account_type": Role.STAFF,
            "designation": "",
            "email": "newstaff@example.test",
            "mobile": "9844455566",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert missing_designation.status_code == 200
    assert "designation" in missing_designation.context["form"].errors

    created = client.post(
        url,
        {
            "account_type": Role.STAFF,
            "designation": "Phlebotomist",
            "email": "newstaff@example.test",
            "mobile": "9844455566",
            "password1": "CorrectHorse9Battery",
            "password2": "CorrectHorse9Battery",
        },
    )
    assert created.status_code == 302
    assert created["Location"] == reverse("staff:queue")
    staff_user = User.objects.get(email="newstaff@example.test")
    assert staff_user.role == Role.STAFF
    assert LabStaff.objects.filter(user=staff_user, designation="Phlebotomist").exists()


@pytest.mark.django_db
def test_login_demo_credentials_panel_is_env_gated(client):
    """Render demo login credentials for all three roles only when enabled via settings."""
    login_url = reverse("accounts:login")
    with override_settings(SHOW_DEMO_CREDENTIALS=False, DEMO_LOGIN_PASSWORD=""):
        hidden = client.get(login_url)
        assert hidden.status_code == 200
        assert b"demo-login-credentials" not in hidden.content

    with override_settings(SHOW_DEMO_CREDENTIALS=True, DEMO_LOGIN_PASSWORD="DemoPass99!"):
        shown = client.get(login_url)
        assert shown.status_code == 200
        assert b"demo-login-credentials" in shown.content
        assert b"patient1@citylab.test" in shown.content
        assert b"staff1@citylab.test" in shown.content
        assert b"admin@citylab.test" in shown.content
        assert b"DemoPass99!" in shown.content
