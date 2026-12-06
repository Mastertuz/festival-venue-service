"""ПР15: представления бронирований, права доступа и защита операций изменения.

Используются общие фикстуры conftest.py: user и another_user (два пользователя), booking и
another_booking (их бронирования), authenticated_client и another_client (клиенты с входом).
Клиент client без входа изображает анонимного посетителя.
"""

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from bookings.models import Booking
from venues.models import Venue

LOGIN_URL = "/users/login/"


def detail_url(booking):
    return reverse("bookings:detail", kwargs={"booking_id": booking.pk})


def edit_url(booking):
    return reverse("bookings:update", kwargs={"booking_id": booking.pk})


def cancel_url(booking):
    return reverse("bookings:cancel", kwargs={"booking_id": booking.pk})


# --- список бронирований ------------------------------------------------------------------------


def test_bookings_list_opens(authenticated_client):
    response = authenticated_client.get(reverse("bookings:list"))
    assert response.status_code == 200
    assert "bookings/booking_list.html" in [t.name for t in response.templates]


def test_bookings_list_contains_user_booking(authenticated_client, booking):
    """В списке — словари (queryset с values()), поэтому поля читаются по ключам."""
    bookings = authenticated_client.get(reverse("bookings:list")).context["bookings"]
    assert len(bookings) == 1
    row = bookings[0]
    assert row["id"] == booking.pk
    assert row["booking_date"] == booking.booking_date
    assert row["venue_name"] == booking.venue.name
    assert row["festival_name"] == booking.festival.name
    assert row["owner_name"] == booking.user.name
    assert row["status"] == "active"


def test_list_shows_own_bookings_and_not_foreign_one(
    authenticated_client, booking, another_booking, another_venue, festival, user
):
    """Два бронирования пользователя и одно чужое: в списке ровно две собственные записи."""
    own_second = Booking.objects.create(
        user=user, venue=Venue.objects.create(name="Третья", capacity=50), festival=festival
    )
    response = authenticated_client.get(reverse("bookings:list"))
    assert response.status_code == 200
    ids = [row["id"] for row in response.context["bookings"]]
    assert sorted(ids) == sorted([booking.pk, own_second.pk])
    assert another_booking.pk not in ids
    assert response.context["total_count"] == 2


def test_another_user_sees_own_booking(another_client, booking, another_booking):
    """Список второго пользователя: его запись есть, чужой нет."""
    bookings = another_client.get(reverse("bookings:list")).context["bookings"]
    assert [row["id"] for row in bookings] == [another_booking.pk]


def test_list_is_empty_for_user_without_bookings(authenticated_client, another_booking):
    response = authenticated_client.get(reverse("bookings:list"))
    assert list(response.context["bookings"]) == []
    assert "Бронирования не найдены" in response.content.decode()


# --- карточка бронирования -----------------------------------------------------------------------


def test_booking_detail_opens_for_owner(authenticated_client, booking):
    response = authenticated_client.get(detail_url(booking))
    assert response.status_code == 200
    assert response.context["booking"] == booking


def test_booking_detail_shows_related_venue_data(authenticated_client, booking):
    html = authenticated_client.get(detail_url(booking)).content.decode()
    assert booking.venue.name in html
    assert booking.festival.name in html
    assert booking.festival.organizer.name in html


def test_missing_booking_gives_404(authenticated_client, db):
    assert authenticated_client.get(reverse("bookings:detail", args=[999999])).status_code == 404


def test_user_opens_own_booking_but_not_foreign_one(authenticated_client, booking, another_booking):
    assert authenticated_client.get(detail_url(booking)).status_code == 200
    assert authenticated_client.get(detail_url(another_booking)).status_code == 404


# --- без входа ---------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["bookings:list", "bookings:create"])
def test_anonymous_user_is_redirected_from_list_and_create(client, db, name):
    url = reverse(name)
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"{LOGIN_URL}?next={url}"


@pytest.mark.parametrize("view", [detail_url, edit_url])
def test_anonymous_user_is_redirected_from_detail_and_edit(client, booking, view):
    response = client.get(view(booking))
    assert response.status_code == 302
    assert response.url.startswith(LOGIN_URL)


def test_anonymous_user_cannot_cancel_booking(client, booking):
    response = client.post(cancel_url(booking))
    assert response.status_code == 302
    assert response.url.startswith(LOGIN_URL)
    booking.refresh_from_db()
    assert booking.status == "active"


def test_anonymous_user_cannot_create_booking(client, festival, venue):
    client.post(reverse("bookings:create"), {"festival": festival.pk, "venue": venue.pk})
    assert Booking.objects.count() == 0


# --- чужие бронирования -------------------------------------------------------------------------


def test_user_cannot_open_edit_form_of_foreign_booking(authenticated_client, another_booking):
    assert authenticated_client.get(edit_url(another_booking)).status_code == 404


def test_user_cannot_change_foreign_booking(authenticated_client, another_booking, venue, festival):
    """POST на чужую правку даёт 404, а данные записи остаются прежними."""
    before = (another_booking.venue_id, another_booking.festival_id, another_booking.user_id)
    response = authenticated_client.post(
        edit_url(another_booking), {"festival": festival.pk, "venue": venue.pk}
    )
    assert response.status_code == 404
    another_booking.refresh_from_db()
    after = (another_booking.venue_id, another_booking.festival_id, another_booking.user_id)
    assert after == before


def test_user_cannot_cancel_foreign_booking(authenticated_client, another_booking):
    response = authenticated_client.post(cancel_url(another_booking))
    assert response.status_code == 404
    another_booking.refresh_from_db()
    assert another_booking.status == "active"


# --- создание -------------------------------------------------------------------------


def test_create_assigns_current_user_as_owner(authenticated_client, user, venue, festival):
    response = authenticated_client.post(
        reverse("bookings:create"), {"festival": festival.pk, "venue": venue.pk}
    )
    assert response.status_code == 302
    assert response.url == reverse("bookings:list")
    created = Booking.objects.get()
    assert created.user == user
    assert created.status == "active"


def test_create_ignores_owner_sent_in_request(
    authenticated_client, user, another_user, venue, festival
):
    authenticated_client.post(
        reverse("bookings:create"),
        {"festival": festival.pk, "venue": venue.pk, "user": another_user.pk},
    )
    assert Booking.objects.get().user == user


def test_create_on_busy_venue_shows_error_and_saves_nothing(authenticated_client, booking):
    response = authenticated_client.post(
        reverse("bookings:create"),
        {"festival": booking.festival.pk, "venue": booking.venue.pk},
    )
    assert response.status_code == 200
    assert response.context["form"].non_field_errors()
    assert Booking.objects.count() == 1


# --- редактирование своего бронирования ------------------------------------------------------


def test_owner_edit_form_opens_with_current_values(authenticated_client, booking):
    response = authenticated_client.get(edit_url(booking))
    assert response.status_code == 200
    assert response.context["form"].instance == booking


def test_owner_edit_saves_changes_without_new_record(
    authenticated_client, booking, user, another_venue
):
    """Правка меняет ту же запись: площадка новая, владелец прежний, записей столько же."""
    response = authenticated_client.post(
        edit_url(booking), {"festival": booking.festival.pk, "venue": another_venue.pk}
    )
    assert response.status_code == 302
    booking.refresh_from_db()
    assert booking.venue == another_venue
    assert booking.user == user
    assert Booking.objects.count() == 1


def test_owner_can_save_booking_without_changes(authenticated_client, booking):
    response = authenticated_client.post(
        edit_url(booking), {"festival": booking.festival.pk, "venue": booking.venue.pk}
    )
    assert response.status_code == 302


@pytest.mark.parametrize("fixture_name", ["cancelled_booking", "completed_booking"])
def test_inactive_booking_cannot_be_edited(authenticated_client, fixture_name, request):
    inactive = request.getfixturevalue(fixture_name)
    assert authenticated_client.get(edit_url(inactive)).status_code == 404


# --- отмена ---------------------------------------------------------------------------


def test_cancel_by_post_changes_status_and_keeps_record(authenticated_client, booking):
    response = authenticated_client.post(cancel_url(booking))
    assert response.status_code == 302
    assert response.url == reverse("bookings:list")
    booking.refresh_from_db()
    assert booking.status == "cancelled"
    assert Booking.objects.filter(pk=booking.pk).exists()
    messages = [str(message) for message in get_messages(response.wsgi_request)]
    assert any("отменено" in message for message in messages)


def test_cancel_by_get_is_not_allowed_and_changes_nothing(authenticated_client, booking):
    response = authenticated_client.get(cancel_url(booking))
    assert response.status_code == 405
    booking.refresh_from_db()
    assert booking.status == "active"


@pytest.mark.parametrize("method", ["put", "delete", "patch"])
def test_cancel_accepts_only_post(authenticated_client, booking, method):
    response = getattr(authenticated_client, method)(cancel_url(booking))
    assert response.status_code == 405
    booking.refresh_from_db()
    assert booking.status == "active"


@pytest.mark.parametrize(
    ("fixture_name", "status"),
    [("cancelled_booking", "cancelled"), ("completed_booking", "completed")],
)
def test_repeated_cancel_of_inactive_booking_gives_404_and_keeps_status(
    authenticated_client, fixture_name, status, request
):
    inactive = request.getfixturevalue(fixture_name)
    response = authenticated_client.post(cancel_url(inactive))
    assert response.status_code == 404
    inactive.refresh_from_db()
    assert inactive.status == status


def test_cancel_of_missing_booking_gives_404(authenticated_client, db):
    assert authenticated_client.post(reverse("bookings:cancel", args=[999999])).status_code == 404


def test_cancelled_booking_frees_the_venue_for_new_booking(
    authenticated_client, booking, another_client, another_user
):
    """После отмены другой пользователь может занять ту же площадку на ту же дату."""
    authenticated_client.post(cancel_url(booking))
    response = another_client.post(
        reverse("bookings:create"),
        {"festival": booking.festival.pk, "venue": booking.venue.pk},
    )
    assert response.status_code == 302
    assert Booking.objects.active().filter(user=another_user).count() == 1
