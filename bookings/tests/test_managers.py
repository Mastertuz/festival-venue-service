"""ПР15: методы BookingQuerySet и менеджера Booking.objects."""

from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission

from bookings.models import Booking
from venues.models import Venue


@pytest.fixture
def three_statuses(user, venue, festival, another_venue):
    """Три бронирования одного пользователя: активное, отменённое и завершённое.

    Площадки разные, чтобы это были независимые записи на одну дату.
    """
    third_venue = Venue.objects.create(name="Третья площадка", capacity=100)
    return {
        Booking.Status.ACTIVE: Booking.objects.create(
            user=user, venue=venue, festival=festival, status=Booking.Status.ACTIVE
        ),
        Booking.Status.CANCELLED: Booking.objects.create(
            user=user, venue=another_venue, festival=festival, status=Booking.Status.CANCELLED
        ),
        Booking.Status.COMPLETED: Booking.objects.create(
            user=user, venue=third_venue, festival=festival, status=Booking.Status.COMPLETED
        ),
    }


def test_active_returns_active_bookings(booking):
    assert booking in Booking.objects.active()


def test_active_excludes_cancelled_and_completed(booking, cancelled_booking, completed_booking):
    active = Booking.objects.active()
    assert booking in active
    assert cancelled_booking not in active
    assert completed_booking not in active


def test_cancelled_returns_cancelled_bookings(cancelled_booking):
    assert cancelled_booking in Booking.objects.cancelled()


def test_completed_returns_completed_bookings(completed_booking):
    assert completed_booking in Booking.objects.completed()


@pytest.mark.parametrize(
    ("method", "status"),
    [
        ("active", Booking.Status.ACTIVE),
        ("cancelled", Booking.Status.CANCELLED),
        ("completed", Booking.Status.COMPLETED),
    ],
)
def test_each_status_method_returns_only_its_own_status(three_statuses, method, status):
    """Параметризованная проверка: каждый метод возвращает записи только своего статуса."""
    result = list(getattr(Booking.objects, method)())
    assert result == [three_statuses[status]]


def test_manager_methods_are_available_on_querysets(three_statuses, user):
    """Методы можно вызывать цепочкой: сначала фильтр пользователя, затем статус."""
    assert list(user.bookings.active()) == [three_statuses[Booking.Status.ACTIVE]]
    assert user.bookings.count() == 3


def test_for_date_returns_bookings_for_selected_date(booking):
    assert booking in Booking.objects.for_date(booking.booking_date)


def test_for_date_excludes_bookings_for_other_dates(booking):
    other_date = booking.booking_date + timedelta(days=1)
    assert booking not in Booking.objects.for_date(other_date)


def test_active_booking_occupies_venue_on_its_date(booking):
    occupied = Booking.objects.active().for_date(booking.booking_date).filter(venue=booking.venue)
    assert occupied.exists()


@pytest.mark.parametrize("fixture_name", ["cancelled_booking", "completed_booking"])
def test_inactive_booking_does_not_occupy_venue(fixture_name, request):
    inactive = request.getfixturevalue(fixture_name)
    occupied = Booking.objects.active().for_date(inactive.booking_date).filter(venue=inactive.venue)
    assert not occupied.exists()


def test_available_to_returns_only_own_bookings_without_permission(booking, another_booking, user):
    result = Booking.objects.available_to(user, "bookings.view_booking")
    assert list(result) == [booking]


def test_available_to_returns_all_bookings_with_permission(booking, another_booking, user):
    user.user_permissions.add(Permission.objects.get(codename="view_booking"))
    user = type(user).objects.get(pk=user.pk)  # права кэшируются на объекте пользователя
    result = Booking.objects.available_to(user, "bookings.view_booking")
    assert set(result) == {booking, another_booking}
