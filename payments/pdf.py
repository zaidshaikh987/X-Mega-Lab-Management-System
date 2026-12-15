"""PDF payment receipt generator for downloadable CityLab transaction receipts."""

from fpdf import FPDF

from booking.models import Appointment
from core.utils import format_slot_date, format_slot_window
from payments.models import Payment


def _safe_text(value: object) -> str:
    """Normalize text cleanly for built-in PDF Helvetica encoding."""
    raw = str(value or "").replace("\u2014", "-").replace("\u2013", "-").replace("\u2022", "*")
    return raw.encode("latin-1", "replace").decode("latin-1")


def generate_receipt_pdf(appointment: Appointment, payment: Payment | None) -> bytes:
    """Render an A4 payment receipt PDF in memory and return raw bytes."""
    pdf = FPDF(format="A4")
    pdf.set_margins(16, 14, 16)
    pdf.add_page()

    pdf.set_text_color(15, 94, 99)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, "CityLab Diagnostics - Official Receipt", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(15, 94, 99)
    pdf.line(16, 25, 194, 25)
    pdf.set_y(30)

    slot_date = format_slot_date(appointment.slot.slot_date)
    slot_win = format_slot_window(appointment.slot.start_time, appointment.slot.end_time)
    meta_rows = [
        ("Appointment", f"#{appointment.pk}", "Sample Code", appointment.sample_code),
        ("Patient", appointment.patient.full_name, "Mobile", appointment.patient.user.mobile),
        (
            "Visit Slot",
            f"{slot_date} ({slot_win})",
            "Collection",
            appointment.get_collection_type_display(),
        ),
        (
            "Payment Status",
            payment.get_status_display() if payment else "Unpaid",
            "Channel",
            payment.get_gateway_method_display() if payment else "-",
        ),
        (
            "Transaction ID",
            (payment.transaction_ref or payment.idempotency_key) if payment else "-",
            "Gateway Note",
            (payment.gateway_note or "-") if payment else "-",
        ),
    ]
    pdf.set_draw_color(203, 213, 225)
    pdf.set_fill_color(248, 250, 252)
    pdf.set_text_color(30, 41, 59)
    for k1, v1, k2, v2 in meta_rows:
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(28, 7, _safe_text(k1), border=1, fill=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(61, 7, _safe_text(v1)[:32], border=1, fill=True)
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(28, 7, _safe_text(k2), border=1, fill=True)
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(61, 7, _safe_text(v2)[:32], border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, "Itemized Charges", new_x="LMARGIN", new_y="NEXT")

    pdf.set_fill_color(15, 94, 99)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(130, 7, "Item", border=1, fill=True)
    pdf.cell(48, 7, "Amount", border=1, fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_text_color(30, 41, 59)
    pdf.set_font("Helvetica", "", 9)
    for item in appointment.items.all():
        pdf.cell(130, 7, _safe_text(item.item_name)[:62], border=1)
        pdf.cell(
            48,
            7,
            _safe_text(item.formatted_price),
            border=1,
            align="R",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(130, 7, "Total", border=1)
    pdf.cell(
        48,
        7,
        _safe_text(appointment.formatted_total),
        border=1,
        align="R",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    return bytes(pdf.output())
