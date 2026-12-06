"""ПР14: владелец бронирования и разграничение доступа между двумя пользователями."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import Client
from django.utils import timezone

from bookings.models import Booking
from bookings.views import (
    BookingCreateView,
    BookingDetailView,
    BookingListView,
    BookingUpdateView,
)
from festivals.models import Festival, Organizer
from venues.models import Venue

pytestmark = pytest.mark.django_db

PASSWORD = "Fest-Test-2026"
User = get_user_model()


def squashed(response):
    return " ".join(response.content.decode().split())


@pytest.fixture
def data(db):
    """Пользователь А с двумя активными бронированиями и пользователь Б с одним."""
    organizer = Organizer.objects.create(name="Арт-Ивент")
    venues = [
        Venue.objects.create(name=name, capacity=1000) for name in ("Парк", "Арена", "Эстрада")
    ]
    today = timezone.localdate()
    festivals = [
        Festival.objects.create(
            name=f"Фестиваль {i}",
            date=today + timedelta(days=10 + i),
            expected_attendees=100,
            organizer=organizer,
        )
        for i in range(4)
    ]
    anna = User.objects.create_user("anna", "anna@example.test", PASSWORD, name="Анна")
    boris = User.objects.create_user("boris", "boris@example.test", PASSWORD, name="Борис")

    def book(user, index):
        return Booking.objects.create(user=user, festival=festivals[index], venue=venues[index])

    return {
        "anna": anna,
        "boris": boris,
        "venues": venues,
        "festivals": festivals,
        "a1": book(anna, 0),
        "a2": book(anna, 1),
        "b1": book(boris, 2),
    }


@pytest.fixture
def anna_client(client, data):
    client.force_login(data["anna"])
    return client


def ids(response):
    return sorted(row["id"] for row in response.context["bookings"])


# --- модель -----------------------------------------------------------------


def test_owner_field_points_to_custom_user_model():
    field = Booking._meta.get_field("user")
    assert field.related_model is User
    assert field.remote_field.related_name == "bookings"
    assert field.remote_field.on_delete.__name__ == "PROTECT"
    assert not field.null


def test_user_with_bookings_cannot_be_deleted(data):
    with pytest.raises(ProtectedError):
        data["anna"].delete()
    assert data["anna"].bookings.count() == 2


@pytest.mark.parametrize(
    "view", [BookingListView, BookingDetailView, BookingCreateView, BookingUpdateView]
)
def test_login_required_mixin_stands_first(view):
    assert view.__bases__[0] is LoginRequiredMixin


# --- без авторизации --------------------------------------------------------


@pytest.mark.parametrize("suffix", ["", "create/", "{pk}/", "{pk}/edit/", "999999/"])
def test_anonymous_user_is_sent_to_login_page(client, data, suffix):
    url = "/bookings/" + suffix.format(pk=data["a1"].pk)
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"/users/login/?next={url}"


@pytest.mark.parametrize("method", ["get", "post"])
def test_anonymous_user_cannot_cancel(client, data, method):
    url = f"/bookings/{data['a1'].pk}/cancel/"
    response = getattr(client, method)(url)
    assert response.status_code == 302 and response.url.startswith("/users/login/")
    data["a1"].refresh_from_db()
    assert data["a1"].status == Booking.Status.ACTIVE


def test_anonymous_post_does_not_create_booking(client, data):
    client.post(
        "/bookings/create/",
        {"festival": data["festivals"][3].pk, "venue": data["venues"][0].pk},
    )
    assert Booking.objects.count() == 3


@pytest.mark.parametrize("url", ["/", "/venues/", "/venues/available/", "/bookings/statistics/"])
def test_public_pages_stay_public(client, anna_client, data, url):
    assert Client().get(url).status_code == 200
    assert anna_client.get(url).status_code == 200


# --- список -----------------------------------------------------------------


def test_each_user_sees_only_own_bookings(data):
    for user, expected in ((data["anna"], ["a1", "a2"]), (data["boris"], ["b1"])):
        client = Client()
        client.force_login(user)
        response = client.get("/bookings/")
        assert ids(response) == sorted(data[key].pk for key in expected)
        assert response.context["total_count"] == len(expected)


@pytest.mark.parametrize(
    "params",
    [
        {"user": "BORIS"},
        {"sort": "user"},
        {"q": "Фестиваль 2"},
        {"venue": "BORIS_VENUE"},
        {"date": "BORIS_DATE"},
    ],
    ids=["user-param", "sort-user", "search", "venue", "date"],
)
def test_filter_parameters_cannot_reveal_other_users_bookings(anna_client, data, params):
    values = {
        "BORIS": data["boris"].pk,
        "BORIS_VENUE": data["b1"].venue_id,
        "BORIS_DATE": data["b1"].festival.date.isoformat(),
    }
    params = {key: values.get(value, value) for key, value in params.items()}
    response = anna_client.get("/bookings/", params)
    assert response.status_code == 200
    assert data["b1"].pk not in ids(response)


def test_own_filters_sorting_and_pagination_still_work(anna_client, data):
    by_date = anna_client.get("/bookings/", {"date": data["a2"].festival.date.isoformat()})
    assert ids(by_date) == [data["a2"].pk]
    by_venue = anna_client.get("/bookings/", {"venue": data["a1"].venue_id})
    assert ids(by_venue) == [data["a1"].pk]
    ordered = anna_client.get("/bookings/", {"sort": "venue", "dir": "desc"})
    assert [row["venue_name"] for row in ordered.context["bookings"]] == ["Парк", "Арена"]


# --- карточка, редактирование, отмена ----------------------------------------


def test_owner_can_open_edit_and_cancel_own_booking(anna_client, data):
    pk = data["a1"].pk
    assert anna_client.get(f"/bookings/{pk}/").status_code == 200
    assert anna_client.get(f"/bookings/{pk}/edit/").status_code == 200
    response = anna_client.post(f"/bookings/{pk}/cancel/")
    assert response.status_code == 302 and response.url == "/bookings/"
    data["a1"].refresh_from_db()
    assert data["a1"].status == Booking.Status.CANCELLED
    assert data["a1"].user == data["anna"]
    active = anna_client.get("/bookings/", {"active": "on"})
    assert ids(active) == [data["a2"].pk]


@pytest.mark.parametrize("target", ["foreign", "missing"])
def test_foreign_and_missing_bookings_give_404(anna_client, data, target):
    pk = data["b1"].pk if target == "foreign" else 999999
    assert anna_client.get(f"/bookings/{pk}/").status_code == 404
    assert anna_client.get(f"/bookings/{pk}/edit/").status_code == 404
    post = {"festival": data["festivals"][3].pk, "venue": data["venues"][0].pk}
    assert anna_client.post(f"/bookings/{pk}/edit/", post).status_code == 404
    assert anna_client.post(f"/bookings/{pk}/cancel/").status_code == 404


def test_foreign_booking_is_not_changed_by_rejected_requests(anna_client, data):
    booking = data["b1"]
    before = (booking.festival_id, booking.venue_id, booking.status, booking.user_id)
    post = {"festival": data["festivals"][3].pk, "venue": data["venues"][0].pk}
    anna_client.post(f"/bookings/{booking.pk}/edit/", post)
    anna_client.post(f"/bookings/{booking.pk}/cancel/")
    booking.refresh_from_db()
    assert (booking.festival_id, booking.venue_id, booking.status, booking.user_id) == before


# --- назначение владельца ----------------------------------------------------


def test_new_booking_belongs_to_current_user_even_if_post_names_another(anna_client, data):
    response = anna_client.post(
        "/bookings/create/",
        {
            "festival": data["festivals"][3].pk,
            "venue": data["venues"][0].pk,
            "user": data["boris"].pk,
        },
    )
    assert response.status_code == 302
    created = Booking.objects.latest("pk")
    assert created.user == data["anna"]


def test_editing_keeps_the_owner(anna_client, data):
    anna_client.post(
        f"/bookings/{data['a1'].pk}/edit/",
        {
            "festival": data["festivals"][3].pk,
            "venue": data["venues"][0].pk,
            "user": data["boris"].pk,
        },
    )
    data["a1"].refresh_from_db()
    assert data["a1"].user == data["anna"]
    assert data["a1"].festival == data["festivals"][3]


# --- шаблоны -----------------------------------------------------------------


def test_venue_page_links_only_own_bookings(client, anna_client, data):
    own, foreign = data["a1"], data["b1"]
    assert f'href="/bookings/{own.pk}/"' in squashed(anna_client.get(own.venue.get_absolute_url()))
    page = squashed(anna_client.get(foreign.venue.get_absolute_url()))
    assert foreign.festival.name in page and f'href="/bookings/{foreign.pk}/"' not in page
    anonymous = squashed(Client().get(own.venue.get_absolute_url()))
    assert f'href="/bookings/{own.pk}/"' not in anonymous


# --- админ-панель ------------------------------------------------------------


def test_user_card_in_admin_shows_only_that_users_bookings(admin_client, data):
    html = squashed(admin_client.get(f"/admin/users/user/{data['anna'].pk}/change/"))
    assert "Бронирования пользователя" in html
    assert "Фестиваль 0" in html and "Фестиваль 1" in html
    assert "Фестиваль 2" not in html


# --- миграция -----------------------------------------------------------------


def test_migration_assigns_owner_to_old_bookings_and_keeps_triggers(transactional_db):
    """Миграция 0007 на базе, где уже есть бронирования без владельца."""
    executor = MigrationExecutor(connection)
    latest = executor.loader.graph.leaf_nodes()
    before = [("bookings", "0006_active_booking_conflict_triggers")]
    try:
        executor.migrate(before)
        old_apps = MigrationExecutor(connection).loader.project_state(before).apps
        organizer = old_apps.get_model("festivals", "Organizer").objects.create(name="О")
        festival = old_apps.get_model("festivals", "Festival").objects.create(
            name="Ф", date=timezone.localdate(), expected_attendees=1, organizer=organizer
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO venues_venue (id, name, capacity, slug) "
                "VALUES (1, 'Парк', 10, 'park-1')"
            )
        old = old_apps.get_model("bookings", "Booking").objects.create(
            festival_id=festival.pk, venue_id=1
        )
    finally:
        MigrationExecutor(connection).migrate(latest)
    owner = Booking.objects.get(pk=old.pk).user
    assert owner.username == "legacy_owner"
    assert not owner.is_active and not owner.has_usable_password()
    with connection.cursor() as cursor:
        cursor.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
        assert {row[0] for row in cursor.fetchall()} == {
            "booking_active_conflict_insert",
            "booking_active_conflict_update",
            "festival_date_conflict_update",
        }
