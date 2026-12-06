"""ПР15: модель Booking — создание, связи, строковое представление и правила предметной области.

Тесты используют общие фикстуры из корневого conftest.py: user, venue, festival, booking,
cancelled_booking, completed_booking и другие.
"""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from bookings.models import Booking
from festivals.models import Festival


def test_booking_creation(booking):
    """Бронирование сохранено, получило ключ и по умолчанию активно."""
    assert booking.pk is not None
    assert booking.status == Booking.Status.ACTIVE
    assert booking.user.username == "test_user"
    assert booking.venue.name == "Тестовая площадка"
    assert booking.festival.name == "Тестовый фестиваль"


def test_booking_relations(booking, user, venue, festival):
    """Связи указывают на те же объекты, которые переданы при создании."""
    assert booking.user == user
    assert booking.venue == venue
    assert booking.festival == festival


def test_related_names_give_reverse_access(booking, user, venue, festival):
    """related_name даёт обратный доступ: user.bookings, venue.bookings, festival.bookings."""
    assert list(user.bookings.all()) == [booking]
    assert list(venue.bookings.all()) == [booking]
    assert list(festival.bookings.all()) == [booking]


def test_status_is_active_by_default(user, venue, festival):
    """Статус не указан при создании — бронирование активно."""
    created = Booking.objects.create(user=user, venue=venue, festival=festival)
    assert created.status == Booking.Status.ACTIVE


def test_booking_date_is_taken_from_festival(booking, festival):
    """Дата бронирования равна дате проведения фестиваля."""
    assert booking.booking_date == festival.date


def test_booking_str_names_festival_and_venue(booking):
    assert str(booking) == "Тестовый фестиваль → Тестовая площадка"


def test_cancel_changes_status_but_keeps_record(booking):
    """cancel() не удаляет запись, а меняет статус и сохраняет его в базе."""
    booking.cancel()
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED
    assert Booking.objects.filter(pk=booking.pk).exists()


def test_complete_changes_status(booking):
    booking.complete()
    booking.refresh_from_db()
    assert booking.status == Booking.Status.COMPLETED


def test_clean_rejects_second_active_booking_for_same_venue_and_date(booking, user):
    """Правило предметной области: одна площадка — одно активное бронирование на дату."""
    duplicate = Booking(user=user, venue=booking.venue, festival=booking.festival)
    with pytest.raises(ValidationError):
        duplicate.clean()


def test_clean_does_not_conflict_with_itself(booking):
    """При редактировании собственная запись не считается конфликтующей."""
    booking.clean()


@pytest.mark.parametrize("blocking_fixture", ["cancelled_booking", "completed_booking"])
def test_clean_allows_booking_when_existing_one_is_not_active(blocking_fixture, request, user):
    """Отменённое и завершённое бронирование площадку не блокирует."""
    existing = request.getfixturevalue(blocking_fixture)
    Booking(user=user, venue=existing.venue, festival=existing.festival).clean()


def test_database_rejects_second_active_booking_without_validation(booking, user):
    """Триггер базы данных (ПР10) срабатывает, даже если clean() не вызывался."""
    with pytest.raises(IntegrityError, match="Площадка уже забронирована"):
        with transaction.atomic():
            Booking.objects.create(user=user, venue=booking.venue, festival=booking.festival)
    assert Booking.objects.count() == 1


def test_same_venue_on_another_date_is_allowed(booking, user, organizer):
    """Та же площадка в другой день бронируется без конфликта."""
    next_festival = Festival.objects.create(
        name="Другой день",
        date=booking.festival.date.replace(year=booking.festival.date.year + 1),
        expected_attendees=10,
        organizer=organizer,
    )
    created = Booking(user=user, venue=booking.venue, festival=next_festival)
    created.clean()
    created.save()
    assert Booking.objects.active().count() == 2


def test_user_with_bookings_cannot_be_deleted(booking, user):
    """on_delete=PROTECT сохраняет историю бронирований."""
    with pytest.raises(ProtectedError):
        user.delete()


def test_venue_with_bookings_cannot_be_deleted(booking, venue):
    with pytest.raises(ProtectedError):
        venue.delete()


def test_default_ordering_is_by_festival_date_then_pk(booking, another_booking):
    assert list(Booking.objects.all()) == [booking, another_booking]
