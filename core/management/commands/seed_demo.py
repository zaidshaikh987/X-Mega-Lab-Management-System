"""Idempotent management command seeding users, catalog items, and slots."""

import os
from datetime import date, time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.crypto import get_random_string

from accounts.models import LabStaff, Patient, User
from booking.models import Appointment
from catalog.models import Test, TestPackage
from core.choices import Gender, Role
from core.management.commands._seed_activity import seed_sample_activity
from scheduling.models import TimeSlot

STAFF_SEED = [
    ("staff1@citylab.test", "9000000011", "Senior Phlebotomist"),
    ("staff2@citylab.test", "9000000012", "Lab Technician"),
    ("staff3@citylab.test", "9000000013", "Front Desk Coordinator"),
]

PATIENTS_SEED = [
    ("patient1@citylab.test", "9000000101", "Asha Menon", Gender.FEMALE, "12 Hill Road"),
    ("patient2@citylab.test", "9000000102", "Rohan Kulkarni", Gender.MALE, "45 Park Lane"),
    ("patient3@citylab.test", "9000000103", "Priya Sharma", Gender.FEMALE, "8 Lake Avenue"),
    ("patient4@citylab.test", "9000000104", "Arjun Verma", Gender.MALE, "19 Residency Road"),
    ("patient5@citylab.test", "9000000105", "Neha Joshi", Gender.FEMALE, "71 Cedar Street"),
]

TESTS_SEED = [
    ("Complete Blood Count", "Haematology", "Blood", False, None, "6 hours", "350.00"),
    ("Fasting Blood Glucose", "Biochemistry", "Blood", True, 8, "4 hours", "180.00"),
    ("HbA1c", "Biochemistry", "Blood", False, None, "6 hours", "450.00"),
    ("Lipid Profile", "Biochemistry", "Blood", True, 12, "8 hours", "600.00"),
    ("Liver Function Test", "Biochemistry", "Blood", False, None, "8 hours", "650.00"),
    ("Kidney Function Test", "Biochemistry", "Blood", False, None, "8 hours", "650.00"),
    ("Thyroid Profile (TSH, T3, T4)", "Endocrinology", "Blood", False, None, "12 hours", "700.00"),
    ("Vitamin D (25-OH)", "Vitamins", "Blood", False, None, "24 hours", "1100.00"),
    ("Vitamin B12", "Vitamins", "Blood", False, None, "24 hours", "850.00"),
    ("Urine Routine & Microscopy", "Pathology", "Urine", False, None, "4 hours", "200.00"),
    ("CRP Quantitative", "Immunology", "Blood", False, None, "6 hours", "500.00"),
    ("Serum Iron & Ferritin", "Haematology", "Blood", True, 8, "12 hours", "750.00"),
]

PACKAGES_SEED = [
    (
        "Basic Health Checkup",
        "Core screening for blood count, sugar, and urine.",
        "650.00",
        ["Complete Blood Count", "Fasting Blood Glucose", "Urine Routine & Microscopy"],
    ),
    (
        "Heart & Cholesterol Panel",
        "Cardiovascular lipid, glucose, and inflammation check.",
        "1350.00",
        ["Lipid Profile", "HbA1c", "CRP Quantitative"],
    ),
    (
        "Complete Annual Wellness",
        "Comprehensive liver, kidney, thyroid, and vitamin screening.",
        "2900.00",
        [
            "Complete Blood Count",
            "Liver Function Test",
            "Kidney Function Test",
            "Thyroid Profile (TSH, T3, T4)",
            "Vitamin D (25-OH)",
            "Vitamin B12",
        ],
    ),
]

SLOT_WINDOWS = [
    (time(8, 0), time(8, 30), 4),
    (time(9, 0), time(9, 30), 4),
    (time(10, 30), time(11, 0), 4),
    (time(15, 0), time(15, 30), 4),
]


class Command(BaseCommand):
    """Populate realistic laboratory demo records idempotently."""

    help = "Seed 1 admin, 3 staff, 5 patients, 12 tests, 3 packages, and 14 days of slots."

    def add_arguments(self, parser) -> None:
        """Accept optional runtime password via flag instead of storing secrets in source."""
        parser.add_argument(
            "--password",
            dest="password",
            default="",
            help=(
                "Password for newly created accounts "
                "(defaults to SEED_DEMO_PASSWORD env or generated string)."
            ),
        )
        parser.add_argument(
            "--show-credentials",
            action="store_true",
            help="Print newly generated runtime password to stdout for local setup only.",
        )

    def _resolve_password(self, explicit: str) -> tuple[str, bool]:
        """Resolve runtime seed password from CLI, env var, or secure random token."""
        if explicit:
            return explicit, False
        env_password = os.environ.get("SEED_DEMO_PASSWORD", "").strip()
        if env_password:
            return env_password, False
        return get_random_string(16), True

    def _sync_existing_password(self, user: User, password: str, sync: bool) -> None:
        """Update an existing demo account password when explicitly configured."""
        if sync and not user.check_password(password):
            user.set_password(password)
            user.save(update_fields=["password"])

    def _seed_admin_and_staff(self, password: str, sync_password: bool = False) -> None:
        """Create 1 admin and 3 lab staff accounts if missing."""
        admin_user = User.objects.filter(username="admin@citylab.test").first()
        if admin_user is None:
            User.objects.create_superuser(
                username="admin@citylab.test",
                email="admin@citylab.test",
                mobile="9000000001",
                password=password,
            )
        else:
            self._sync_existing_password(admin_user, password, sync_password)
        for email, mobile, designation in STAFF_SEED:
            user = User.objects.filter(username=email).first()
            if user is None:
                user = User.objects.create_staff(
                    username=email, email=email, mobile=mobile, password=password
                )
            else:
                self._sync_existing_password(user, password, sync_password)
            LabStaff.objects.get_or_create(user=user, defaults={"designation": designation})

    def _seed_patients(self, password: str, sync_password: bool = False) -> None:
        """Create 5 patient accounts and profiles if missing."""
        for email, mobile, full_name, gender, address in PATIENTS_SEED:
            user = User.objects.filter(username=email).first()
            if user is None:
                user = User.objects.create_patient(
                    username=email, email=email, mobile=mobile, password=password
                )
            else:
                self._sync_existing_password(user, password, sync_password)
            Patient.objects.get_or_create(
                user=user,
                defaults={"full_name": full_name, "gender": gender, "address": address},
            )

    def _seed_catalog(self) -> None:
        """Create 12 diagnostic tests and 3 bundled health packages idempotently."""
        tests_by_name: dict[str, Test] = {}
        for name, cat, sample, fasting, hours, report_time, price in TESTS_SEED:
            test_item, _ = Test.objects.get_or_create(
                name=name,
                defaults={
                    "category": cat,
                    "sample_type": sample,
                    "fasting_required": fasting,
                    "fasting_hours": hours,
                    "report_time": report_time,
                    "price": Decimal(price),
                    "is_active": True,
                },
            )
            tests_by_name[name] = test_item

        for pkg_name, desc, price, test_names in PACKAGES_SEED:
            pkg, _ = TestPackage.objects.get_or_create(
                name=pkg_name,
                defaults={"description": desc, "price": Decimal(price), "is_active": True},
            )
            pkg.tests.set([tests_by_name[item] for item in test_names])

    def _seed_slots(self) -> None:
        """Create 14 days of bookable appointment windows starting today."""
        start_day = date.today()
        for day_offset in range(14):
            slot_day = start_day + timedelta(days=day_offset)
            for start_t, end_t, capacity in SLOT_WINDOWS:
                TimeSlot.objects.get_or_create(
                    slot_date=slot_day,
                    start_time=start_t,
                    defaults={"end_time": end_t, "max_bookings": capacity, "is_active": True},
                )

    def handle(self, *args, **options) -> None:
        """Run all seed phases atomically and print summary counts."""
        password, was_generated = self._resolve_password(options["password"])
        with transaction.atomic():
            self._seed_admin_and_staff(password, sync_password=not was_generated)
            self._seed_patients(password, sync_password=not was_generated)
            self._seed_catalog()
            self._seed_slots()
            seed_sample_activity()
        if was_generated and options["show_credentials"]:
            self.stdout.write(f"Generated local seed password: {password}")
        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {User.objects.filter(role=Role.PATIENT).count()} patients, "
                f"{Test.objects.count()} tests, {TestPackage.objects.count()} packages, "
                f"{TimeSlot.objects.count()} slots, {Appointment.objects.count()} appointments."
            )
        )
