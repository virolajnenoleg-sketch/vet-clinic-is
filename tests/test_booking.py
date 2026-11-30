"""Онлайн-запись: слоты, защита от двойного бронирования, отмена."""
import pytest

from autoservice.services.base import ConflictError, ValidationError

DATA = dict(clientName="Пётр Сидоров", phone="+7 900 111-22-33", carInfo="Kia Rio", serviceType="Диагностика")


def test_generate_slots_skips_sunday(s):
    created = s.booking.generateSlots("2026-11-29", 3)  # вс, пн, вт
    assert created == 2 * 8 * 2  # воскресенье пропущено; 8 часов, 2 поста
    assert s.booking.getFreeSlots("2026-11-29") == []


def test_free_slots_count_posts(s):
    s.booking.generateSlots("2026-11-30", 1)
    slots = {x["time"]: x for x in s.booking.getFreeSlots("2026-11-30")}
    assert slots["10:00"]["free"] == 2 and "13:00" not in slots


def test_book_slot_reduces_free_and_assigns_post(s):
    s.booking.generateSlots("2026-11-30", 1)
    r = s.booking.bookSlot("2026-11-30", "10:00", **DATA)
    assert r["post"] == 1 and r["booking"]["phone"] == "+7(900)111-22-33"
    assert {x["time"]: x["free"] for x in s.booking.getFreeSlots("2026-11-30")}["10:00"] == 1


def test_same_slot_cannot_be_booked_three_times(s):
    s.booking.generateSlots("2026-11-30", 1)
    s.booking.bookSlot("2026-11-30", "11:00", **DATA)
    s.booking.bookSlot("2026-11-30", "11:00", **DATA)
    with pytest.raises(ConflictError) as err:
        s.booking.bookSlot("2026-11-30", "11:00", **DATA)
    assert err.value.code == "slot-taken"
    assert s.db.execute("SELECT COUNT(*) FROM bookings").fetchone()[0] == 2  # неудачная заявка откатилась


def test_cancel_frees_slot(s):
    s.booking.generateSlots("2026-11-30", 1)
    token = s.booking.bookSlot("2026-11-30", "12:00", **DATA)["cancelToken"]
    s.booking.cancelBooking(token)
    assert {x["time"]: x["free"] for x in s.booking.getFreeSlots("2026-11-30")}["12:00"] == 2
    with pytest.raises(ConflictError):
        s.booking.cancelBooking(token)


def test_past_time_and_bad_data(s):
    s.booking.generateSlots("2026-11-28", 1)
    with pytest.raises(ValidationError):
        s.booking.bookSlot("2026-11-28", "09:00", **DATA)  # сейчас 10:00
    with pytest.raises(ValidationError):
        s.booking.bookSlot("2026-11-30", "10:00", **{**DATA, "phone": "123"})
    with pytest.raises(ValidationError):
        s.booking.bookSlot("2026-11-30", "10:00", **{**DATA, "serviceType": "Мойка золотом"})
