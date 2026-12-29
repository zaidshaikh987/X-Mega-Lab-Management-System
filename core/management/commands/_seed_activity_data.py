"""Static sample appointment specifications used by seed_demo."""

from dataclasses import dataclass

from core.choices import (
    AppointmentStatus as St,
)
from core.choices import (
    CollectionType as Ct,
)
from core.choices import (
    GatewayMethod as Gm,
)
from core.choices import (
    PaymentMode,
    PaymentStatus,
)


@dataclass(frozen=True)
class DemoSpec:
    """Declarative specification for one seeded demo appointment."""

    code: str
    email: str
    day_off: int
    slot_idx: int
    mode: str
    status: str
    pay_mode: str
    pay_method: str
    pay_status: str
    tests: tuple[str, ...] = ()
    pkgs: tuple[str, ...] = ()
    staff: str = ""
    params: tuple[tuple[str, str, str, str, str], ...] = ()
    fb: tuple[int, str] | None = None


DEMO_SPECS = [
    DemoSpec(
        "CLB-DEMO-001",
        "patient1@citylab.test",
        0,
        0,
        Ct.LAB_VISIT,
        St.BOOKED,
        PaymentMode.PAY_AT_LAB,
        Gm.CASH,
        PaymentStatus.PENDING,
        tests=("Complete Blood Count", "Fasting Blood Glucose"),
    ),
    DemoSpec(
        "CLB-DEMO-002",
        "patient2@citylab.test",
        0,
        1,
        Ct.HOME_COLLECTION,
        St.CONFIRMED,
        PaymentMode.ONLINE_DEMO,
        Gm.UPI,
        PaymentStatus.PAID,
        tests=("Lipid Profile", "HbA1c"),
        staff="staff1@citylab.test",
    ),
    DemoSpec(
        "CLB-DEMO-003",
        "patient3@citylab.test",
        0,
        2,
        Ct.LAB_VISIT,
        St.SAMPLE_COLLECTED,
        PaymentMode.ONLINE_DEMO,
        Gm.CARD,
        PaymentStatus.PAID,
        pkgs=("Basic Health Checkup",),
    ),
    DemoSpec(
        "CLB-DEMO-004",
        "patient4@citylab.test",
        0,
        3,
        Ct.LAB_VISIT,
        St.PROCESSING,
        PaymentMode.ONLINE_DEMO,
        Gm.NETBANKING,
        PaymentStatus.PAID,
        pkgs=("Heart & Cholesterol Panel",),
    ),
    DemoSpec(
        "CLB-DEMO-005",
        "patient1@citylab.test",
        0,
        1,
        Ct.HOME_COLLECTION,
        St.REPORT_READY,
        PaymentMode.ONLINE_DEMO,
        Gm.UPI,
        PaymentStatus.PAID,
        tests=("Complete Blood Count", "Fasting Blood Glucose", "Lipid Profile"),
        staff="staff1@citylab.test",
        params=(
            ("Complete Blood Count", "Hemoglobin", "13.8", "g/dL", "12.0 - 15.5"),
            ("Complete Blood Count", "WBC Total Count", "6900", "/mcL", "4000 - 11000"),
            ("Fasting Blood Glucose", "Plasma Glucose", "94", "mg/dL", "70 - 99"),
            ("Lipid Profile", "Total Cholesterol", "178", "mg/dL", "< 200"),
        ),
    ),
    DemoSpec(
        "CLB-DEMO-006",
        "patient1@citylab.test",
        1,
        1,
        Ct.HOME_COLLECTION,
        St.COMPLETED,
        PaymentMode.ONLINE_DEMO,
        Gm.CARD,
        PaymentStatus.PAID,
        pkgs=("Complete Annual Wellness",),
        staff="staff2@citylab.test",
        params=(
            ("Thyroid Profile (TSH, T3, T4)", "TSH", "2.1", "mIU/L", "0.4 - 4.5"),
            ("Vitamin D (25-OH)", "25-OH Vitamin D", "36", "ng/mL", "30 - 100"),
            ("Vitamin B12", "Serum B12", "420", "pg/mL", "200 - 900"),
        ),
        fb=(5, "Phlebotomist arrived on schedule and PDF report was clear."),
    ),
    DemoSpec(
        "CLB-DEMO-007",
        "patient5@citylab.test",
        1,
        2,
        Ct.LAB_VISIT,
        St.COMPLETED,
        PaymentMode.ONLINE_DEMO,
        Gm.WALLET,
        PaymentStatus.PAID,
        tests=("Thyroid Profile (TSH, T3, T4)", "Vitamin D (25-OH)"),
        params=(
            ("Thyroid Profile (TSH, T3, T4)", "TSH", "2.8", "mIU/L", "0.4 - 4.5"),
            ("Vitamin D (25-OH)", "25-OH Vitamin D", "31", "ng/mL", "30 - 100"),
        ),
        fb=(4, "Quick front-desk check-in and easy online report download."),
    ),
    DemoSpec(
        "CLB-DEMO-008",
        "patient2@citylab.test",
        2,
        0,
        Ct.LAB_VISIT,
        St.CANCELLED,
        PaymentMode.ONLINE_DEMO,
        Gm.CARD,
        PaymentStatus.REFUNDED,
        tests=("Vitamin B12",),
    ),
    DemoSpec(
        "CLB-DEMO-009",
        "patient3@citylab.test",
        2,
        2,
        Ct.HOME_COLLECTION,
        St.BOOKED,
        PaymentMode.PAY_AT_LAB,
        Gm.CASH,
        PaymentStatus.PENDING,
        tests=("CRP Quantitative",),
        pkgs=("Basic Health Checkup",),
    ),
]
