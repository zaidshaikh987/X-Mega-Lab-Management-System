"""Tests covering T-3.2 Catalog models, selectors, services, and views."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from catalog.models import Test, TestPackage
from tests.factories import TestFactory, TestPackageFactory


@pytest.mark.django_db
def test_test_price_positive_and_unique_name():
    """T-3.2.5: Reject non-positive prices and duplicate test names."""
    bad = Test(
        name="Zero Test",
        category="Biochemistry",
        sample_type="Blood",
        report_time="4 hours",
        price=Decimal("0.00"),
    )
    with pytest.raises(ValidationError):
        bad.full_clean()
    with pytest.raises(IntegrityError), transaction.atomic():
        bad.save()

    TestFactory(name="Lipid Profile")
    with pytest.raises(IntegrityError), transaction.atomic():
        Test.objects.create(
            name="Lipid Profile",
            category="Biochemistry",
            sample_type="Blood",
            report_time="6 hours",
            price=Decimal("500.00"),
        )


@pytest.mark.django_db
def test_admin_can_crud_test_patient_forbidden(admin_client, patient_client, staff_client):
    """T-3.2.1: Admin creates, edits, deletes tests; patient and staff get 403."""
    create_url = reverse("catalog:test_create")
    assert patient_client.get(create_url).status_code == 403
    assert patient_client.post(create_url, {"name": "Blocked"}).status_code == 403
    assert staff_client.post(create_url, {"name": "Blocked"}).status_code == 403

    resp = admin_client.post(
        create_url,
        {
            "name": "Thyroid Profile",
            "category": "Endocrinology",
            "sample_type": "Blood",
            "fasting_required": False,
            "report_time": "12 hours",
            "price": "650.00",
            "preparation_notes": "Morning sample preferred.",
            "is_active": True,
        },
    )
    assert resp.status_code == 302
    created = Test.objects.get(name="Thyroid Profile")

    edit_url = reverse("catalog:test_update", kwargs={"pk": created.pk})
    assert patient_client.post(edit_url, {"name": "Hack"}).status_code == 403
    edit_resp = admin_client.post(
        edit_url,
        {
            "name": "Thyroid Profile Total",
            "category": "Endocrinology",
            "sample_type": "Blood",
            "fasting_required": True,
            "fasting_hours": 8,
            "report_time": "12 hours",
            "price": "700.00",
            "preparation_notes": "8 hour fast.",
            "is_active": True,
        },
    )
    assert edit_resp.status_code == 302
    created.refresh_from_db()
    assert created.price == Decimal("700.00")

    del_url = reverse("catalog:test_delete", kwargs={"pk": created.pk})
    assert patient_client.post(del_url).status_code == 403
    assert admin_client.post(del_url).status_code == 302
    assert not Test.objects.filter(pk=created.pk).exists()


@pytest.mark.django_db
def test_inactive_tests_hidden_from_patients_visible_to_admin(client, patient_client, admin_client):
    """T-3.2.2: Inactive tests stay hidden from patients/anonymous and visible to admin."""
    active = TestFactory(name="HbA1c", is_active=True)
    hidden = TestFactory(name="Obsolete Assay", is_active=False)

    list_url = reverse("catalog:list")
    anon_resp = client.get(list_url)
    assert anon_resp.status_code == 200
    assert b"HbA1c" in anon_resp.content
    assert b"Obsolete Assay" not in anon_resp.content

    patient_resp = patient_client.get(list_url)
    assert b"Obsolete Assay" not in patient_resp.content
    assert (
        patient_client.get(reverse("catalog:test_detail", kwargs={"pk": hidden.pk})).status_code
        == 404
    )
    assert (
        patient_client.get(reverse("catalog:test_detail", kwargs={"pk": active.pk})).status_code
        == 200
    )

    admin_resp = admin_client.get(reverse("catalog:manage"))
    assert admin_resp.status_code == 200
    assert b"Obsolete Assay" in admin_resp.content


@pytest.mark.django_db
def test_catalog_search_and_filters(client):
    """T-3.2.3 & T-3.2.4: Search and category/sample_type filtering plus detail rendering."""
    cbc = TestFactory(
        name="Complete Blood Count",
        category="Haematology",
        sample_type="Blood",
        fasting_required=False,
        report_time="6 hours",
        price=Decimal("350.00"),
    )
    urine = TestFactory(
        name="Urine Routine",
        category="Pathology",
        sample_type="Urine",
        fasting_required=False,
        report_time="4 hours",
        price=Decimal("200.00"),
    )
    list_url = reverse("catalog:list")

    by_name = client.get(list_url, {"q": "Complete"})
    assert b"Complete Blood Count" in by_name.content
    assert b"Urine Routine" not in by_name.content

    by_cat = client.get(list_url, {"category": "Pathology"})
    assert b"Urine Routine" in by_cat.content
    assert b"Complete Blood Count" not in by_cat.content

    by_sample = client.get(list_url, {"sample_type": "Blood"})
    assert b"Complete Blood Count" in by_sample.content
    assert b"Urine Routine" not in by_sample.content

    detail = client.get(reverse("catalog:test_detail", kwargs={"pk": cbc.pk}))
    assert detail.status_code == 200
    assert b"350.00 INR" in detail.content
    assert b"Blood" in detail.content
    assert b"6 hours" in detail.content
    assert b"No fasting" in detail.content
    assert str(urine) == "Urine Routine"


@pytest.mark.django_db
def test_package_crud_and_detail(admin_client, client, sample_test):
    """Verify admin CRUD and public detail display for TestPackage."""
    create_url = reverse("catalog:package_create")
    resp = admin_client.post(
        create_url,
        {
            "name": "Basic Wellness",
            "description": "Essential annual blood screen.",
            "price": "1200.00",
            "tests": [sample_test.pk],
            "is_active": True,
        },
    )
    assert resp.status_code == 302
    pkg = TestPackage.objects.get(name="Basic Wellness")
    assert pkg.tests.count() == 1

    detail = client.get(reverse("catalog:package_detail", kwargs={"pk": pkg.pk}))
    assert detail.status_code == 200
    assert b"1,200.00 INR" in detail.content or b"1200.00 INR" in detail.content
    assert b"Complete Blood Count" in detail.content

    pkg2 = TestPackageFactory()
    assert str(pkg2) == pkg2.name

    # Edit & delete package
    edit_pkg = admin_client.post(
        reverse("catalog:package_update", kwargs={"pk": pkg.pk}),
        {
            "name": "Basic Wellness Plus",
            "description": "Updated panel.",
            "price": "1350.00",
            "tests": [sample_test.pk],
            "is_active": True,
        },
    )
    assert edit_pkg.status_code == 302
    assert (
        admin_client.post(reverse("catalog:package_delete", kwargs={"pk": pkg.pk})).status_code
        == 302
    )
    assert not TestPackage.objects.filter(pk=pkg.pk).exists()


@pytest.mark.django_db
def test_form_rejects_duplicate_and_non_positive_price(admin_client, sample_test):
    """T-3.2.5: Forms reject duplicate names and price <= 0."""
    dup_resp = admin_client.post(
        reverse("catalog:test_create"),
        {
            "name": "complete blood count",
            "category": "Haematology",
            "sample_type": "Blood",
            "report_time": "6 hours",
            "price": "0.00",
            "is_active": True,
        },
    )
    assert dup_resp.status_code == 200
    assert "name" in dup_resp.context["form"].errors
    assert "price" in dup_resp.context["form"].errors

    pkg = TestPackageFactory(name="Heart Check")
    pkg_dup = admin_client.post(
        reverse("catalog:package_create"),
        {
            "name": "heart check",
            "description": "Dup",
            "price": "-5.00",
            "tests": [sample_test.pk],
            "is_active": True,
        },
    )
    assert pkg_dup.status_code == 200
    assert "name" in pkg_dup.context["form"].errors
    assert "price" in pkg_dup.context["form"].errors
    assert pkg.name == "Heart Check"


@pytest.mark.django_db
def test_delete_booked_test_or_package_handled_gracefully(
    admin_client, patient, future_slot, sample_test
):
    """9.5: Deleting a test or package linked to an appointment redirects with error."""
    from tests.factories import AppointmentFactory, AppointmentItemFactory

    pkg = TestPackageFactory(name="Protected Panel")
    appt = AppointmentFactory(patient=patient, slot=future_slot)
    AppointmentItemFactory(appointment=appt, test=sample_test, unit_price=sample_test.price)
    AppointmentItemFactory(appointment=appt, test=None, package=pkg, unit_price=pkg.price)

    test_del_resp = admin_client.post(
        reverse("catalog:test_delete", kwargs={"pk": sample_test.pk}),
        follow=True,
    )
    assert test_del_resp.status_code == 200
    assert b"Deactivate it instead" in test_del_resp.content
    assert Test.objects.filter(pk=sample_test.pk).exists()

    pkg_del_resp = admin_client.post(
        reverse("catalog:package_delete", kwargs={"pk": pkg.pk}),
        follow=True,
    )
    assert pkg_del_resp.status_code == 200
    assert b"Deactivate it instead" in pkg_del_resp.content
    assert TestPackage.objects.filter(pk=pkg.pk).exists()


@pytest.mark.django_db
def test_package_search_matches_included_tests_and_empty_filter_copy(client):
    """Health package search matches included test names/categories and clear empty message."""
    lipid = TestFactory(name="Lipid Profile", category="Biochemistry", sample_type="Blood")
    panel = TestPackageFactory(name="Heart & Cholesterol Panel", description="Cardiac panel")
    panel.tests.add(lipid)

    match_resp = client.get(reverse("catalog:list"), {"q": "Lipid"})
    assert match_resp.status_code == 200
    assert b"Heart &amp; Cholesterol Panel" in match_resp.content

    cat_resp = client.get(reverse("catalog:list"), {"category": "Biochemistry"})
    assert b"Heart &amp; Cholesterol Panel" in cat_resp.content

    none_resp = client.get(reverse("catalog:list"), {"q": "NoSuchPanelXYZ"})
    assert b"No matching health packages found." in none_resp.content


@pytest.mark.django_db
def test_catalog_xhr_partial_and_patient_cart_state(patient_client, sample_test):
    """XHR catalog requests return results partial and highlight items already in session cart."""
    pkg = TestPackageFactory(name="Cardiac Care Pack", price=Decimal("900.00"))
    pkg.tests.add(sample_test)
    patient_client.post(
        reverse("booking:cart_add"),
        {"test_id": sample_test.pk, "action": "add"},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )

    xhr_resp = patient_client.get(
        reverse("catalog:list"),
        {"q": sample_test.name},
        HTTP_X_REQUESTED_WITH="XMLHttpRequest",
    )
    assert xhr_resp.status_code == 200
    assert b"<html" not in xhr_resp.content
    assert sample_test.name.encode("utf-8") in xhr_resp.content
    assert b"Added" in xhr_resp.content

    full_resp = patient_client.get(reverse("catalog:list"))
    assert full_resp.context["cart_count"] == 1
    assert full_resp.context["cart_total"] == sample_test.formatted_price

    fasting_test = TestFactory(
        name="Fasting Insulin", category="Biochemistry", sample_type="Blood", fasting_required=True
    )
    fasting_pkg = TestPackageFactory(name="Fasting Panel")
    fasting_pkg.tests.add(fasting_test)
    no_fast_resp = patient_client.get(reverse("catalog:list"), {"fasting": "none"})
    assert sample_test.name.encode("utf-8") in no_fast_resp.content
    assert b"Fasting Insulin" not in no_fast_resp.content
    assert b"Fasting Panel" not in no_fast_resp.content


@pytest.mark.django_db
def test_home_portal_surfaces_featured_catalog_and_patient_next_step(
    client, patient_client, patient, staff, future_slot, sample_test
):
    """Home page highlights active upcoming bookings and ready reports for signed-in patients."""
    from django.core.files.uploadedfile import SimpleUploadedFile

    from core.choices import AppointmentStatus
    from reports.models import Report
    from tests.factories import AppointmentFactory

    anon_home = client.get(reverse("home"))
    assert anon_home.status_code == 200
    assert sample_test.name.encode("utf-8") in anon_home.content

    upcoming = AppointmentFactory(
        patient=patient, slot=future_slot, status=AppointmentStatus.CONFIRMED
    )
    up_home = patient_client.get(reverse("home"))
    assert up_home.context["next_appointment"] == upcoming
    assert b"Upcoming visit" in up_home.content

    upcoming.status = AppointmentStatus.REPORT_READY
    upcoming.save(update_fields=["status"])
    Report.objects.create(
        appointment=upcoming,
        file=SimpleUploadedFile("r.pdf", b"%PDF-1.4 ready", content_type="application/pdf"),
        uploaded_by=staff.user,
    )
    ready_home = patient_client.get(reverse("home"))
    assert ready_home.context["ready_appointment"] == upcoming
    assert b"Download lab report" in ready_home.content
