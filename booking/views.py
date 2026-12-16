"""Thin views driving the 4-step booking wizard and appointment actions."""

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import FormView, TemplateView

from accounts.selectors import get_patient_for_user
from booking.cart import clear_cart, load_cart, save_cart, serialize_cart_items
from booking.forms import CartItemSelectionForm, SlotCollectionForm
from booking.selectors import (
    get_appointment_for_actor,
    resolve_cart_catalog_summary,
)
from booking.services import BookingPayload, book_appointment, cancel_appointment
from booking.tracking import (
    build_appointment_qr_svg,
    build_lifecycle_steps,
    build_parameter_displays,
    build_tracking_url,
)
from core.choices import CollectionType, Role
from core.exceptions import AppError
from core.mixins import RoleRequiredMixin
from core.utils import format_currency
from scheduling.selectors import get_slot_or_404


class BookingStep1TestsView(RoleRequiredMixin, FormView):
    """Step 1: Choose diagnostic tests and packages into the session cart."""

    required_roles = (Role.PATIENT,)
    template_name = "booking/step1_tests.html"
    form_class = CartItemSelectionForm

    def get_initial(self):
        """Pre-select tests and packages already stored in the session cart."""
        cart = load_cart(self.request.session)
        return {"test_ids": cart.test_ids, "package_ids": cart.package_ids}

    def get_context_data(self, **kwargs):
        """Attach current cart count and running total for Step 1 summary."""
        context = super().get_context_data(**kwargs)
        cart = load_cart(self.request.session)
        tests, packages, total = resolve_cart_catalog_summary(cart.test_ids, cart.package_ids)
        context["cart_count"] = len(tests) + len(packages)
        context["cart_total"] = format_currency(total)
        return context

    def form_valid(self, form):
        """Save selected item IDs into the session cart and move to Step 2."""
        cart = load_cart(self.request.session)
        cart.test_ids = [item.pk for item in form.cleaned_data["test_ids"]]
        cart.package_ids = [pkg.pk for pkg in form.cleaned_data["package_ids"]]
        save_cart(self.request.session, cart)
        return redirect("booking:step2")


def _update_id_list(ids: list[int], raw_id: str | None, action: str) -> bool | None:
    """Apply add/remove/toggle mutation to one ID list and return membership state."""
    if not raw_id or not raw_id.isdigit():
        return None
    item_id = int(raw_id)
    present = item_id in ids
    if action == "remove" or (action == "toggle" and present):
        while item_id in ids:
            ids.remove(item_id)
        return False
    if not present:
        ids.append(item_id)
    return True


class BookingAddItemView(RoleRequiredMixin, View):
    """Quick-add or toggle a single test or package in the session cart."""

    required_roles = (Role.PATIENT,)
    http_method_names = ["post"]

    def post(self, request):
        """Update session cart item and return JSON for AJAX or redirect to Step 1."""
        cart = load_cart(request.session)
        action = request.POST.get("action", "add")
        test_state = _update_id_list(cart.test_ids, request.POST.get("test_id"), action)
        pkg_state = _update_id_list(cart.package_ids, request.POST.get("package_id"), action)
        save_cart(request.session, cart)
        in_cart = test_state if test_state is not None else bool(pkg_state)
        if request.headers.get("X-Requested-With") == "XMLHttpRequest":
            tests, packages, total = resolve_cart_catalog_summary(cart.test_ids, cart.package_ids)
            items, max_fasting = serialize_cart_items(tests, packages)
            return JsonResponse(
                {
                    "ok": True,
                    "in_cart": in_cart,
                    "cart_count": len(items),
                    "cart_total": format_currency(total),
                    "cart_items": items,
                    "cart_max_fasting": max_fasting,
                    "step1_url": reverse("booking:step1"),
                }
            )
        messages.success(request, "Added to your booking selection.")
        return redirect("booking:step1")


class BookingStep2SlotView(RoleRequiredMixin, FormView):
    """Step 2: Choose appointment time slot and lab/home collection mode."""

    required_roles = (Role.PATIENT,)
    template_name = "booking/step2_slot.html"
    form_class = SlotCollectionForm

    def dispatch(self, request, *args, **kwargs):
        """Ensure Step 1 has at least one selected item before selecting a slot."""
        if request.user.is_authenticated and request.user.role == Role.PATIENT:
            cart = load_cart(request.session)
            if not cart.test_ids and not cart.package_ids:
                messages.warning(request, "Select at least one test or package first.")
                return redirect("booking:step1")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        """Populate saved slot, collection mode, and patient address default."""
        cart = load_cart(self.request.session)
        patient = get_patient_for_user(self.request.user)
        default_addr = cart.address or (patient.address if patient else "")
        return {
            "slot": cart.slot_id,
            "collection_type": cart.collection_type,
            "address": default_addr,
            "notes": cart.notes,
        }

    def form_valid(self, form):
        """Store chosen slot and collection details in session and move to Step 3."""
        cleaned = form.cleaned_data
        cart = load_cart(self.request.session)
        cart.slot_id = cleaned["slot"].pk
        cart.collection_type = cleaned["collection_type"]
        cart.address = cleaned.get("address", "")
        cart.notes = cleaned.get("notes", "")
        save_cart(self.request.session, cart)
        return redirect("booking:step3")


class BookingStep3ReviewView(RoleRequiredMixin, TemplateView):
    """Step 3: Review snapshotted prices and slot details, then book atomically."""

    required_roles = (Role.PATIENT,)
    template_name = "booking/step3_review.html"

    def dispatch(self, request, *args, **kwargs):
        """Redirect back to earlier wizard steps if session cart is incomplete."""
        if request.user.is_authenticated and request.user.role == Role.PATIENT:
            cart = load_cart(request.session)
            if not cart.test_ids and not cart.package_ids:
                return redirect("booking:step1")
            if not cart.slot_id:
                return redirect("booking:step2")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        """Prepare itemized summary, collection copy, and formatted total."""
        context = super().get_context_data(**kwargs)
        cart = load_cart(self.request.session)
        tests, packages, total = resolve_cart_catalog_summary(cart.test_ids, cart.package_ids)
        slot = get_slot_or_404(cart.slot_id)
        context.update(
            {
                "cart": cart,
                "tests": tests,
                "packages": packages,
                "slot": slot,
                "formatted_total": format_currency(total),
                "is_home": cart.collection_type == CollectionType.HOME_COLLECTION,
            }
        )
        return context

    def post(self, request):
        """Create Appointment atomically, clear cart, and proceed to detail/payment."""
        cart = load_cart(request.session)
        patient = get_patient_for_user(request.user)
        if patient is None:
            messages.error(request, "Complete your patient profile before booking.")
            return redirect("accounts:profile")
        try:
            appointment = book_appointment(
                BookingPayload(
                    patient=patient,
                    slot_id=cart.slot_id,
                    collection_type=cart.collection_type,
                    address=cart.address,
                    test_ids=cart.test_ids,
                    package_ids=cart.package_ids,
                    notes=cart.notes,
                )
            )
        except AppError as exc:
            messages.error(request, str(exc))
            return redirect("booking:step2")
        clear_cart(request.session)
        messages.success(request, "Appointment booked. Choose your payment option.")
        return redirect(reverse("payments:checkout", kwargs={"appointment_pk": appointment.pk}))


class AppointmentDetailView(RoleRequiredMixin, TemplateView):
    """Display an appointment's status, items, QR code, lifecycle timeline, and actions."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)
    template_name = "booking/detail.html"

    def get_context_data(self, **kwargs):
        """Load appointment enforcing patient ownership check alongside QR & lifecycle data."""
        context = super().get_context_data(**kwargs)
        appointment = get_appointment_for_actor(self.kwargs["pk"], self.request.user)
        context.update(
            {
                "appointment": appointment,
                "can_cancel": appointment.status in ("BOOKED", "CONFIRMED"),
                "qr_svg": build_appointment_qr_svg(appointment, self.request),
                "tracking_url": build_tracking_url(appointment, self.request),
                "lifecycle_steps": build_lifecycle_steps(appointment),
                "tracking_events": appointment.events.all(),
                "structured_parameters": build_parameter_displays(
                    getattr(appointment, "report", None)
                ),
            }
        )
        return context


class AppointmentCancelView(RoleRequiredMixin, View):
    """Cancel an eligible BOOKED or CONFIRMED appointment via POST."""

    required_roles = (Role.PATIENT, Role.STAFF, Role.ADMIN)
    http_method_names = ["post"]

    def post(self, request, pk: int):
        """Validate ownership and cancel appointment through booking service."""
        appointment = get_appointment_for_actor(pk, request.user)
        try:
            cancel_appointment(appointment, request.user)
            messages.success(request, "Appointment cancelled.")
        except AppError as exc:
            messages.error(request, str(exc))
        return redirect("booking:detail", pk=appointment.pk)
