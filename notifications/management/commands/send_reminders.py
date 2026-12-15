"""Management command sending automated Email and SMS appointment reminders."""

from django.core.management.base import BaseCommand

from notifications.services import send_upcoming_appointment_reminders


class Command(BaseCommand):
    """Dispatch upcoming appointment reminders idempotently."""

    help = "Send Email and SMS reminders for active appointments starting within N hours."

    def add_arguments(self, parser) -> None:
        """Accept configurable lookahead window in hours."""
        parser.add_argument("--hours", type=int, default=24)

    def handle(self, *args, **options) -> None:
        """Execute reminder dispatcher and output delivered count."""
        sent = send_upcoming_appointment_reminders(hours_ahead=options["hours"])
        self.stdout.write(self.style.SUCCESS(f"Dispatched {sent} reminder(s)."))
