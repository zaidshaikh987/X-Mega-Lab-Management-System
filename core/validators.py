"""Shared field validators for core domain primitives."""

import re

from django.core.exceptions import ValidationError

MOBILE_PATTERN = re.compile(r"^(?:\+\d{1,3})?[6-9]\d{9}$")


def validate_mobile(value: str) -> None:
    """Ensure the mobile number is a valid 10-digit number with optional country code."""
    cleaned = (value or "").strip()
    if not MOBILE_PATTERN.match(cleaned):
        raise ValidationError("Enter a valid 10-digit mobile number (optional +country code).")
