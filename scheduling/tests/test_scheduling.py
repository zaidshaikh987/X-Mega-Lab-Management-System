"""Tests for TimeSlot model constraints, capacity properties, services, and admin CRUD."""

from datetime import date, time, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from scheduling.models import TimeSlot
from scheduling.selectors import list_upcoming_open_slots
from tests.factories import TimeSlotFactory


@pytest.mark.django_db
def test_timeslot_clean_rejects_end_before_start():
    """Verify TimeSlot.clean enforces end_time > start_time."""
    slot = TimeSlot(
        slot_date=date.today() + timedelta(days=3),
        start_time=time(10, 0),
        end_time=time(9, 30),
        max_bookings=2,
    )
    with pytest.raises(ValidationError):
        slot.full_clean()


@pytest.mark.django_db
def test_timeslot_unique_date_and_start_time(future_slot):
    """Ensure duplicate (slot_date, start_time) pairs raise IntegrityError."""
    with pytest.raises(IntegrityError), transaction.atomic():
        TimeSlot.objects.create(
            slot_date=future_slot.slot_date,
            start_time=future_slot.start_time,
            end_time=time(9, 45),
            max_bookings=2,
        )


@pytest.mark.django_db
def test_timeslot_capacity_properties(future_slot):
    """Verify booked_count, remaining_capacity, is_full, and __str__."""
    assert future_slot.booked_count == 0
    assert future_slot.remaining_capacity == 3
    assert not future_slot.is_full
    assert str(future_slot.slot_date) in str(future_slot)


@pytest.mark.django_db
def test_upcoming_open_slots_excludes_past_and_inactive(future_slot):
    """Selectors only return active slots from today onward."""
    past = TimeSlotFactory(
        slot_date=date.today() - timedelta(days=1),
        start_time=time(8, 0),
        end_time=time(8, 30),
    )
    inactive = TimeSlotFactory(
        slot_date=date.today() + timedelta(days=4),
        start_time=time(11, 0),
        end_time=time(11, 30),
        is_active=False,
    )
    open_slots = list(list_upcoming_open_slots())
    assert future_slot in open_slots
    assert past not in open_slots
    assert inactive not in open_slots


@pytest.mark.django_db
def test_admin_slot_crud_and_patient_staff_forbidden(admin_client, patient_client, staff_client):
    """Admin can create, edit, and delete slots; patient/staff get 403."""
    list_url = reverse("scheduling:manage")
    create_url = reverse("scheduling:slot_create")
    assert patient_client.get(list_url).status_code == 403
    assert staff_client.get(list_url).status_code == 403

    slot_day = (date.today() + timedelta(days=5)).isoformat()
    bad_resp = admin_client.post(
        create_url,
        {
            "slot_date": slot_day,
            "start_time": "11:00",
            "end_time": "10:30",
            "max_bookings": 4,
            "is_active": True,
        },
    )
    assert bad_resp.status_code == 200
    assert bad_resp.context["form"].errors

    ok_resp = admin_client.post(
        create_url,
        {
            "slot_date": slot_day,
            "start_time": "11:00",
            "end_time": "11:30",
            "max_bookings": 4,
            "is_active": True,
        },
    )
    assert ok_resp.status_code == 302
    created = TimeSlot.objects.get(slot_date=slot_day, start_time=time(11, 0))

    edit_url = reverse("scheduling:slot_update", kwargs={"pk": created.pk})
    assert (
        admin_client.post(
            edit_url,
            {
                "slot_date": slot_day,
                "start_time": "11:00",
                "end_time": "11:45",
                "max_bookings": 6,
                "is_active": True,
            },
        ).status_code
        == 302
    )
    created.refresh_from_db()
    assert created.max_bookings == 6

    assert admin_client.get(list_url).status_code == 200
    del_url = reverse("scheduling:slot_delete", kwargs={"pk": created.pk})
    assert admin_client.post(del_url).status_code == 302
    assert not TimeSlot.objects.filter(pk=created.pk).exists()
