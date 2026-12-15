"""PDF generator rendering clean downloadable CityLab diagnostic reports."""

from dataclasses import dataclass
from io import BytesIO

from fpdf import FPDF

from booking.models import Appointment
from core.utils import format_slot_date, format_slot_window, render_qr_png


@dataclass(frozen=True)
class ReportPdfInput:
    """Inputs required to build a structured laboratory PDF document."""

    appointment: Appointment
    parameters: list
    verified_by: str


def _safe_text(value: object) -> str:
    """Normalize text cleanly for built-in PDF Helvetica encoding."""
    raw = str(value or "").replace("\u2014", "-").replace("\u2013", "-").replace("\u2022", "*")
    return raw.encode("latin-1", "replace").decode("latin-1")


def _extract_row_fields(row) -> tuple[str, str, str, str, str]:
    """Extract formatted columns from either dict or ReportParameter instance."""
    if isinstance(row, dict):
        return (
            _safe_text(row.get("test_name", "")),
            _safe_text(row.get("parameter_name", "")),
            _safe_text(row.get("observed_value", "")),
            _safe_text(row.get("unit", "") or "-"),
            _safe_text(row.get("reference_range", "")),
        )
    return (
        _safe_text(row.test_name),
        _safe_text(row.parameter_name),
        _safe_text(row.observed_value),
        _safe_text(row.unit or "-"),
        _safe_text(row.reference_range),
    )


def _draw_header(pdf: FPDF, appointment: Appointment) -> None:
    """Draw top laboratory banner and embedded QR tracking code."""
    pdf.set_text_color(15, 94, 99)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(135, 8, "CityLab Diagnostics", new_x="LEFT", new_y="NEXT")
    pdf.set_text_color(71, 85, 105)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        135,
        6,
        _safe_text(f"Diagnostic Laboratory Report | Sample ID: {appointment.sample_code}"),
        new_x="LEFT",
        new_y="NEXT",
    )
    qr_png = render_qr_png(f"/booking/track/{appointment.tracking_token}/", scale=3)
    pdf.image(BytesIO(qr_png), x=168, y=10, w=26)
    pdf.set_draw_color(15, 94, 99)
    pdf.line(14, 38, 196, 38)
    pdf.set_y(42)


def _draw_patient_box(pdf: FPDF, appointment: Appointment, verified_by: str) -> None:
    """Render patient demographics and appointment metadata rows."""
    patient = appointment.patient
    age_text = f"{patient.age} yrs" if patient.age is not None else "-"
    slot_date = format_slot_date(appointment.slot.slot_date)
    slot_win = format_slot_window(appointment.slot.start_time, appointment.slot.end_time)
    pairs = [
        ("Patient", patient.full_name, "Appointment", f"#{appointment.pk}"),
        (
            "Gender / Age",
            f"{patient.get_gender_display()} / {age_text}",
            "Slot",
            f"{slot_date} ({slot_win})",
        ),
        ("Mobile", patient.user.mobile, "Collection", appointment.get_collection_type_display()),
        ("Sample Code", appointment.sample_code, "Verified By", verified_by),
    ]
    pdf.set_draw_color(203, 213, 225)
    pdf.set_fill_color(248, 250, 252)
    pdf.set_text_color(30, 41, 59)
    for k1, v1, k2, v2 in pairs:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(28, 7, _safe_text(k1), border=1, fill=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(63, 7, _safe_text(v1)[:34], border=1, fill=True)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(28, 7, _safe_text(k2), border=1, fill=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(63, 7, _safe_text(v2)[:34], border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)


def _draw_results_table(pdf: FPDF, appointment: Appointment, parameters: list) -> None:
    """Render laboratory measurements alongside standard reference ranges."""
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(30, 41, 59)
    pdf.cell(0, 7, "Laboratory Test Results & Reference Ranges", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    widths = [44, 44, 28, 20, 46]
    headers = ["Test", "Parameter", "Observed", "Unit", "Reference Range"]
    pdf.set_fill_color(15, 94, 99)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    for width, head in zip(widths, headers, strict=True):
        pdf.cell(width, 7, head, border=1, fill=True)
    pdf.ln()

    rows = (
        [_extract_row_fields(r) for r in parameters]
        if parameters
        else [
            (_safe_text(item.item_name), "Panel completed", "Attached file", "-", "Lab verified")
            for item in appointment.items.all()
        ]
    )
    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "", 8.5)
    for idx, row in enumerate(rows):
        fill = idx % 2 == 1
        pdf.set_fill_color(230, 244, 244)
        for width, cell_val in zip(widths, row, strict=True):
            pdf.cell(width, 7, cell_val[:28], border=1, fill=fill)
        pdf.ln()


def generate_lab_report_pdf(data: ReportPdfInput) -> bytes:
    """Render an A4 CityLab diagnostic report PDF in memory and return raw bytes."""
    pdf = FPDF(format="A4")
    pdf.set_margins(14, 12, 14)
    pdf.add_page()
    _draw_header(pdf, data.appointment)
    _draw_patient_box(pdf, data.appointment, data.verified_by)
    _draw_results_table(pdf, data.appointment, data.parameters)
    pdf.ln(6)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(71, 85, 105)
    pdf.multi_cell(
        0,
        5,
        "Note: Measured laboratory values and standard reference intervals are provided "
        "for physician review. Please discuss these results with your clinician.",
    )
    return bytes(pdf.output())
