"""Focused formatting and QR rendering helpers shared across apps."""

from decimal import Decimal, InvalidOperation
from io import BytesIO

import segno


def format_currency(amount) -> str:
    """Format a numeric or Decimal amount with two decimals and INR suffix."""
    try:
        quantized = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return "0.00 INR"
    return f"{quantized:,.2f} INR"


def format_slot_date(slot_date) -> str:
    """Format a date object uniformly across screens as '15 Dec 2026'."""
    if slot_date is None:
        return ""
    return f"{slot_date.day} {slot_date.strftime('%b %Y')}"


def format_slot_window(start_time, end_time) -> str:
    """Format a time range consistently in 12-hour format."""
    if start_time is None or end_time is None:
        return ""
    start = start_time.strftime("%I:%M %p").lstrip("0")
    end = end_time.strftime("%I:%M %p").lstrip("0")
    return f"{start} - {end}"


def render_qr_svg(payload: str, scale: int = 4) -> str:
    """Render an inline SVG QR code for sample tracking pages."""
    buf = BytesIO()
    qr = segno.make(payload, error="M")
    qr.save(buf, kind="svg", scale=scale, xmldecl=False, border=2, dark="#0f5e63")
    return buf.getvalue().decode("utf-8")


def render_qr_png(payload: str, scale: int = 4) -> bytes:
    """Render raw PNG QR code bytes for embedding inside PDF documents."""
    buf = BytesIO()
    qr = segno.make(payload, error="M")
    qr.save(buf, kind="png", scale=scale, border=2, dark="#0f5e63")
    return buf.getvalue()
