"""Focused formatting helpers shared across views and templates."""

from decimal import Decimal, InvalidOperation


def format_currency(amount) -> str:
    """Format a numeric or Decimal amount with two decimals and INR suffix."""
    try:
        quantized = Decimal(str(amount)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        return "0.00 INR"
    return f"{quantized:,.2f} INR"
