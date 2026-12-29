"""Idempotent sample appointments, payments, QR events, reports, and feedback."""

from datetime import date, timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.utils import timezone

from accounts.models import LabStaff, Patient, User
from booking.models import Appointment, AppointmentItem, SampleTrackingEvent
from catalog.models import Test, TestPackage
from core.choices import (
    AppointmentStatus as St,
)
from core.choices import (
    CollectionType as Ct,
)
from core.choices import (
    NotificationChannel,
    PaymentStatus,
)
from core.management.commands._seed_activity_data import DEMO_SPECS, DemoSpec
from feedback.models import Feedback
from notifications.models import Notification
from payments.models import Payment
from reports.models import Report, ReportParameter
from reports.pdf import ReportPdfInput, generate_lab_report_pdf
from scheduling.models import TimeSlot

_STAGE_SEQUENCE = [
    (St.BOOKED, "Appointment booked"),
    (St.CONFIRMED, "Confirmed by lab"),
    (St.SAMPLE_COLLECTED, "Sample collected"),
    (St.PROCESSING, "In laboratory processing"),
    (St.REPORT_READY, "Report ready"),
    (St.COMPLETED, "Completed"),
]


def _create_events(appt: Appointment, actor: User) -> None:
    """Write sequential tracking milestones matching the appointment status."""
    if appt.status == St.CANCELLED:
        for stage, title in ((St.BOOKED, "Appointment booked"), (St.CANCELLED, "Cancelled")):
            SampleTrackingEvent.objects.create(
                appointment=appt, stage=stage, title=title, actor=actor
            )
        return
    for stage, title in _STAGE_SEQUENCE:
        SampleTrackingEvent.objects.create(appointment=appt, stage=stage, title=title, actor=actor)
        if stage == appt.status:
            break


def _create_report(appt: Appointment, spec: DemoSpec, uploader: User) -> None:
    """Persist structured ReportParameter rows and a generated PDF report."""
    report = Report.objects.create(appointment=appt, uploaded_by=uploader)
    rows = [
        ReportParameter.objects.create(
            report=report,
            test_name=t_name,
            parameter_name=p_name,
            observed_value=obs,
            unit=unit,
            reference_range=ref,
            sort_order=idx,
        )
        for idx, (t_name, p_name, obs, unit, ref) in enumerate(spec.params)
    ]
    pdf = generate_lab_report_pdf(ReportPdfInput(appt, rows, uploader.email))
    report.file.save(f"{spec.code}.pdf", ContentFile(pdf), save=True)


def _create_payment_and_alert(appt: Appointment, spec: DemoSpec, idx: int) -> None:
    """Attach a payment record and confirmation email audit entry."""
    is_settled = spec.pay_status in (PaymentStatus.PAID, PaymentStatus.REFUNDED)
    Payment.objects.create(
        appointment=appt,
        amount=appt.total_amount,
        mode=spec.pay_mode,
        gateway_method=spec.pay_method,
        transaction_ref=f"CLB-TXN-DEMO{idx:03d}",
        status=spec.pay_status,
        idempotency_key=f"demo-seed-pay-{idx:03d}",
        paid_at=timezone.now() if is_settled else None,
    )
    Notification.objects.create(
        user=appt.patient.user,
        appointment=appt,
        channel=NotificationChannel.EMAIL,
        recipient=appt.patient.user.email,
        kind="booking_confirmed",
        message=f"Appointment #{appt.pk} ({spec.code}) scheduled for {appt.slot.slot_date}.",
        status="SENT",
    )


def _create_appointment_record(spec: DemoSpec, idx: int, slot: TimeSlot, uploader: User) -> None:
    """Create a sample appointment with items, payment, events, report, and feedback."""
    patient = Patient.objects.select_related("user").get(user__email=spec.email)
    staff = LabStaff.objects.filter(user__email=spec.staff).first()
    tests = list(Test.objects.filter(name__in=spec.tests))
    pkgs = list(TestPackage.objects.filter(name__in=spec.pkgs))
    total = sum((t.price for t in tests), Decimal("0.00")) + sum(
        (p.price for p in pkgs), Decimal("0.00")
    )
    now = timezone.now()
    is_home = spec.mode == Ct.HOME_COLLECTION
    appt = Appointment.objects.create(
        patient=patient,
        slot=slot,
        collection_type=spec.mode,
        address=patient.address if is_home else "",
        status=spec.status,
        sample_code=spec.code,
        assigned_staff=staff,
        estimated_arrival=(now + timedelta(hours=2)) if (is_home and staff) else None,
        total_amount=total,
        confirmed_at=now if spec.status != St.BOOKED else None,
        cancelled_at=now if spec.status == St.CANCELLED else None,
    )
    for item in tests:
        AppointmentItem.objects.create(appointment=appt, test=item, unit_price=item.price)
    for pkg in pkgs:
        AppointmentItem.objects.create(appointment=appt, package=pkg, unit_price=pkg.price)
    _create_payment_and_alert(appt, spec, idx)
    _create_events(appt, uploader)
    if spec.params:
        _create_report(appt, spec, uploader)
    if spec.fb:
        Feedback.objects.create(appointment=appt, rating=spec.fb[0], comments=spec.fb[1])


def seed_sample_activity() -> int:
    """Populate realistic sample bookings once so dashboards and queues show live activity."""
    if Appointment.objects.filter(sample_code__startswith="CLB-DEMO-").exists():
        return 0
    uploader = User.objects.filter(email="staff1@citylab.test").first()
    if uploader is None:
        return 0
    base_day = date.today()
    created = 0
    for idx, spec in enumerate(DEMO_SPECS, start=1):
        slots = list(
            TimeSlot.objects.filter(slot_date=base_day + timedelta(days=spec.day_off)).order_by(
                "start_time"
            )
        )
        if spec.slot_idx >= len(slots):
            continue
        _create_appointment_record(spec, idx, slots[spec.slot_idx], uploader)
        created += 1
    return created
