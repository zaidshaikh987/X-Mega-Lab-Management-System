"""Domain exception hierarchy translated into user-facing HTTP errors."""


class AppError(Exception):
    """Base class for expected domain invariant errors."""


class SlotUnavailable(AppError):
    """Raised when a time slot has no remaining booking capacity."""


class DuplicateBooking(AppError):
    """Raised when a duplicate booking submission is detected."""


class InvalidTransition(AppError):
    """Raised when an appointment status transition is not permitted."""


class PaymentMismatch(AppError):
    """Raised when a payment amount does not match the appointment total."""


class ReportNotAllowed(AppError):
    """Raised when a report upload violates workflow or file constraints."""
