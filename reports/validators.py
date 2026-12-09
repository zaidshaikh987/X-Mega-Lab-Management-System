"""Validators checking report file extension, MIME type, signature, and size."""

import mimetypes
from pathlib import Path

from django.core.exceptions import ValidationError

ALLOWED_REPORT_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}
ALLOWED_REPORT_MIMES = {"application/pdf", "image/png", "image/jpeg"}
GENERIC_UPLOAD_MIMES = {"", "text/plain", "application/octet-stream"}
MAX_REPORT_BYTES = 10 * 1024 * 1024
BLOCKED_SIGNATURES = (b"MZ", b"\x7fELF", b"<!DOCTYPE", b"<html", b"<script")


def validate_report_extension(uploaded_file) -> None:
    """Allow only PDF, PNG, and JPG report filenames."""
    suffix = Path(uploaded_file.name).suffix.lower()
    if suffix not in ALLOWED_REPORT_EXTENSIONS:
        raise ValidationError("Only PDF, PNG, and JPG files are allowed.")


def validate_report_size(uploaded_file) -> None:
    """Reject empty files or files exceeding 10 MB."""
    if uploaded_file.size <= 0:
        raise ValidationError("Uploaded file is empty.")
    if uploaded_file.size > MAX_REPORT_BYTES:
        raise ValidationError("Report file size must not exceed 10 MB.")


def validate_report_mime(uploaded_file) -> None:
    """Verify MIME type and reject executable or script file headers."""
    guessed_mime, _ = mimetypes.guess_type(uploaded_file.name)
    if guessed_mime not in ALLOWED_REPORT_MIMES:
        raise ValidationError("Unsupported report file format.")

    declared_mime = (getattr(uploaded_file, "content_type", "") or "").lower()
    if declared_mime not in GENERIC_UPLOAD_MIMES and declared_mime not in ALLOWED_REPORT_MIMES:
        raise ValidationError("Uploaded file content type is not allowed.")

    head = uploaded_file.read(16)
    uploaded_file.seek(0)
    if any(head.startswith(sig) for sig in BLOCKED_SIGNATURES):
        raise ValidationError("File content appears unsafe or executable.")


def validate_report_file(uploaded_file) -> None:
    """Run extension, size, and MIME/signature checks on a report file."""
    validate_report_extension(uploaded_file)
    validate_report_size(uploaded_file)
    validate_report_mime(uploaded_file)
