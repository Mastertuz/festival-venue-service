"""ПР15: модели Organizer и Festival."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from bookings.models import Booking
from festivals.models import Festival


def test_organizer_str_returns_name(organizer):
    assert str(organizer) == "Тестовый организатор"


def test_festival_creation_and_relation(festival, organizer):
    assert festival.pk is not None
    assert festival.organizer == organizer
    assert list(organizer.festivals.all()) == [festival]


def test_festival_str_returns_name(festival):
    assert str(festival) == "Тестовый фестиваль"


def test_festivals_are_ordered_by_date(organizer, festival):
    earlier = Festival.objects.create(
        name="Раньше",
        date=festival.date.replace(year=festival.date.year - 1),
        expected_attendees=10,
        organizer=organizer,
    )
    assert list(Festival.objects.all()) == [earlier, festival]


def test_organizer_with_festivals_cannot_be_deleted(festival, organizer):
    with pytest.raises(ProtectedError):
        organizer.delete()


def test_expected_attendees_must_be_positive(organizer, festival):
    with pytest.raises(IntegrityError), transaction.atomic():
        Festival.objects.create(
            name="Пустой", date=festival.date, expected_attendees=0, organizer=organizer
        )


def test_moving_festival_onto_busy_date_is_rejected(booking, venue, user, organizer):
    """Перенос фестиваля с активной бронью на занятую площадкой дату запрещён."""
    other = Festival.objects.create(
        name="Другой день",
        date=booking.festival.date.replace(year=booking.festival.date.year + 1),
        expected_attendees=10,
        organizer=organizer,
    )
    Booking.objects.create(user=user, venue=venue, festival=other)
    other.date = booking.festival.date
    with pytest.raises(ValidationError):
        other.clean()
