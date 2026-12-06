"""ПР15: маршруты приложения bookings."""

import pytest
from django.urls import resolve, reverse

from bookings import views


def test_bookings_list_url():
    assert reverse("bookings:list") == "/bookings/"


def test_booking_detail_url():
    assert reverse("bookings:detail", kwargs={"booking_id": 7}) == "/bookings/7/"


def test_booking_update_url():
    assert reverse("bookings:update", kwargs={"booking_id": 7}) == "/bookings/7/edit/"


def test_booking_cancel_url():
    assert reverse("bookings:cancel", kwargs={"booking_id": 7}) == "/bookings/7/cancel/"


def test_booking_create_url():
    assert reverse("bookings:create") == "/bookings/create/"


def test_statistics_url():
    assert reverse("bookings:statistics") == "/bookings/statistics/"


@pytest.mark.parametrize(
    ("path", "view_name"),
    [
        ("/bookings/", "BookingListView"),
        ("/bookings/create/", "BookingCreateView"),
        ("/bookings/7/", "BookingDetailView"),
        ("/bookings/7/edit/", "BookingUpdateView"),
        ("/bookings/7/cancel/", "booking_cancel"),
        ("/bookings/statistics/", "statistics"),
    ],
)
def test_paths_resolve_to_expected_views(path, view_name):
    match = resolve(path)
    assert getattr(match.func, "view_class", match.func).__name__ == view_name
    assert match.app_name == "bookings"
    assert hasattr(views, view_name)


def test_statistics_is_not_taken_for_booking_id():
    """Статический адрес стоит раньше <int:booking_id>, поэтому пересечения нет."""
    assert resolve("/bookings/statistics/").url_name == "statistics"
    assert resolve("/bookings/create/").url_name == "create"


def test_non_numeric_booking_id_does_not_resolve(client, db):
    assert client.get("/bookings/abc/").status_code == 404
