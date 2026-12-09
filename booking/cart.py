"""Session-backed booking cart helpers persisting wizard choices across requests."""

from dataclasses import dataclass, field

from core.choices import CollectionType

CART_SESSION_KEY = "booking_cart"


@dataclass
class CartState:
    """Structured session representation of the 4-step booking wizard."""

    test_ids: list[int] = field(default_factory=list)
    package_ids: list[int] = field(default_factory=list)
    slot_id: int | None = None
    collection_type: str = CollectionType.LAB_VISIT
    address: str = ""
    notes: str = ""


def load_cart(session) -> CartState:
    """Restore CartState from the Django session."""
    raw = session.get(CART_SESSION_KEY, {})
    return CartState(
        test_ids=[int(pk) for pk in raw.get("test_ids", [])],
        package_ids=[int(pk) for pk in raw.get("package_ids", [])],
        slot_id=int(raw["slot_id"]) if raw.get("slot_id") else None,
        collection_type=raw.get("collection_type", CollectionType.LAB_VISIT),
        address=raw.get("address", ""),
        notes=raw.get("notes", ""),
    )


def save_cart(session, cart: CartState) -> None:
    """Persist CartState cleanly into the Django session."""
    session[CART_SESSION_KEY] = {
        "test_ids": list(dict.fromkeys(cart.test_ids)),
        "package_ids": list(dict.fromkeys(cart.package_ids)),
        "slot_id": cart.slot_id,
        "collection_type": cart.collection_type,
        "address": cart.address,
        "notes": cart.notes,
    }
    session.modified = True


def clear_cart(session) -> None:
    """Remove booking cart state from the session after successful submit."""
    if CART_SESSION_KEY in session:
        del session[CART_SESSION_KEY]
        session.modified = True
