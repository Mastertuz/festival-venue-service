"""ПР15: модель Venue (площадка) и её связь с бронированием."""

import pytest
from django.db import IntegrityError, transaction

from bookings.models import Booking
from venues.models import LARGE_VENUE_CAPACITY, Venue


def test_venue_and_related_booking_are_saved(booking, venue):
    """Площадка и связанное с ней бронирование сохранены, связь двусторонняя."""
    assert venue.pk is not None and booking.pk is not None
    assert venue.name == "Тестовая площадка"
    assert venue.capacity == 500
    assert booking.venue == venue
    assert list(venue.bookings.all()) == [booking]


def test_venue_str_returns_name(venue):
    assert str(venue) == "Тестовая площадка"


def test_slug_is_built_from_transliterated_name_and_pk(venue):
    assert venue.slug == f"testovaia-ploshchadka-{venue.pk}"


def test_get_absolute_url_uses_slug(venue):
    assert venue.get_absolute_url() == f"/venues/{venue.slug}/"


@pytest.mark.parametrize(
    ("capacity", "expected"),
    [
        (LARGE_VENUE_CAPACITY - 1, False),
        (LARGE_VENUE_CAPACITY, True),
        (LARGE_VENUE_CAPACITY + 1, True),
    ],
)
def test_is_large_is_computed_by_database(db, capacity, expected):
    """Вычисляемое поле is_large определяет база данных по вместимости."""
    created = Venue.objects.create(name="Граница", capacity=capacity)
    created.refresh_from_db()
    assert created.is_large is expected


@pytest.mark.parametrize(("attendees", "suitable"), [(499, True), (500, True), (501, False)])
def test_is_suitable_for_compares_capacity_with_attendees(venue, attendees, suitable):
    assert venue.is_suitable_for(attendees) is suitable


def test_venue_is_available_without_bookings(venue, festival):
    assert venue.is_available_on(festival.date) is True


def test_active_booking_makes_venue_unavailable(booking, venue):
    assert venue.is_available_on(booking.booking_date) is False


@pytest.mark.parametrize("fixture_name", ["cancelled_booking", "completed_booking"])
def test_inactive_booking_does_not_make_venue_unavailable(fixture_name, request, venue):
    inactive = request.getfixturevalue(fixture_name)
    assert venue.is_available_on(inactive.booking_date) is True


def test_capacity_must_be_positive(db):
    """Ограничение CHECK на уровне базы данных."""
    with pytest.raises(IntegrityError), transaction.atomic():
        Venue.objects.create(name="Нулевая", capacity=0)


def test_venues_are_ordered_by_name(db):
    Venue.objects.create(name="Б", capacity=1)
    Venue.objects.create(name="А", capacity=1)
    assert [venue.name for venue in Venue.objects.all()] == ["А", "Б"]


def test_booking_manager_finds_only_this_venues_bookings(booking, another_booking, venue):
    assert list(Booking.objects.filter(venue=venue)) == [booking]
