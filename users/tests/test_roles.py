"""ПР14: группы, разрешения, собственный контекстный процессор и команда setup_roles."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command
from django.test import Client, RequestFactory
from django.utils import timezone

from bookings.models import Booking
from festivals.models import Festival, Organizer
from users.context_processors import navigation_context
from users.management.commands.setup_roles import GROUP_NAME
from venues.models import Venue

pytestmark = pytest.mark.django_db

User = get_user_model()


def squashed(response):
    return " ".join(response.content.decode().split())


@pytest.fixture
def data(db):
    organizer = Organizer.objects.create(name="Арт-Ивент")
    festival = Festival.objects.create(
        name="Фестиваль",
        date=timezone.localdate() + timedelta(days=10),
        expected_attendees=100,
        organizer=organizer,
    )
    anna = User.objects.create_user("anna", name="Анна")
    boris = User.objects.create_user("boris", name="Борис")
    venue = Venue.objects.create(name="Парк", capacity=1000)
    return {
        "anna": anna,
        "boris": boris,
        "foreign": Booking.objects.create(user=boris, festival=festival, venue=venue),
    }


def logged_in(user):
    client = Client()
    client.force_login(user)
    return client


def fresh(user):
    """Пользователь, заново прочитанный из базы: права кэшируются на объекте."""
    return User.objects.get(pk=user.pk)


def grant(user, codename):
    user.user_permissions.add(
        Permission.objects.get(codename=codename, content_type__app_label="bookings")
    )


def test_custom_permission_is_created_by_migration():
    permission = Permission.objects.get(codename="cancel_booking")
    assert permission.name == "Может отменять любые бронирования"
    assert permission.content_type == ContentType.objects.get_for_model(Booking)


def test_command_creates_group_with_permissions_and_adds_user(data, capsys):
    call_command("setup_roles", "anna")
    call_command("setup_roles", "anna")  # повторный запуск ничего не дублирует
    group = Group.objects.get(name=GROUP_NAME)
    assert sorted(group.permissions.values_list("codename", flat=True)) == [
        "cancel_booking",
        "change_booking",
        "view_booking",
    ]
    anna = fresh(data["anna"])
    assert list(anna.groups.all()) == [group]
    assert anna.has_perms(
        ["bookings.view_booking", "bookings.change_booking", "bookings.cancel_booking"]
    )
    assert not anna.has_perm("bookings.delete_booking")
    assert not fresh(data["boris"]).has_perm("bookings.change_booking")
    assert "bookings.cancel_booking" in capsys.readouterr().out


def test_command_with_unknown_login_changes_nothing(data):
    with pytest.raises(CommandError, match="nobody"):
        call_command("setup_roles", "anna", "nobody")
    assert not Group.objects.exists()


def test_individual_permission_can_be_added_and_removed_from_code(data):
    anna = data["anna"]
    grant(anna, "view_booking")
    assert fresh(anna).has_perm("bookings.view_booking")
    anna.user_permissions.remove(Permission.objects.get(codename="view_booking"))
    assert not fresh(anna).has_perm("bookings.view_booking")


@pytest.mark.parametrize(
    ("codename", "view", "edit", "cancel"),
    [
        (None, 404, 404, 404),
        ("view_booking", 200, 404, 404),
        ("change_booking", 404, 200, 404),
        ("cancel_booking", 404, 404, 302),
    ],
)
def test_each_permission_opens_only_its_own_action(data, codename, view, edit, cancel):
    if codename:
        grant(data["anna"], codename)
    client = logged_in(data["anna"])
    pk = data["foreign"].pk
    assert client.get(f"/bookings/{pk}/").status_code == view
    assert client.get(f"/bookings/{pk}/edit/").status_code == edit
    assert client.post(f"/bookings/{pk}/cancel/").status_code == cancel
    data["foreign"].refresh_from_db()
    expected = Booking.Status.CANCELLED if cancel == 302 else Booking.Status.ACTIVE
    assert data["foreign"].status == expected
    assert data["foreign"].user == data["boris"]


def test_manager_sees_all_bookings_badge_and_buttons(data):
    call_command("setup_roles", "anna")
    pk = data["foreign"].pk
    html = squashed(logged_in(data["anna"]).get("/bookings/"))
    assert "Менеджер</span>" in html
    assert f'href="/bookings/{pk}/edit/"' in html and f'action="/bookings/{pk}/cancel/"' in html
    assert "— Борис" in html


def test_manager_editing_keeps_original_owner(data):
    call_command("setup_roles", "anna")
    booking = data["foreign"]
    response = logged_in(data["anna"]).post(
        f"/bookings/{booking.pk}/edit/",
        {"festival": booking.festival_id, "venue": booking.venue_id},
    )
    assert response.status_code == 302
    booking.refresh_from_db()
    assert booking.user == data["boris"]


def test_view_permission_shows_booking_without_edit_buttons(data):
    grant(data["anna"], "view_booking")
    pk = data["foreign"].pk
    client = logged_in(data["anna"])
    for url in ("/bookings/", f"/bookings/{pk}/"):
        html = squashed(client.get(url))
        assert "Борис" in html
        assert f'href="/bookings/{pk}/edit/"' not in html
        assert f'action="/bookings/{pk}/cancel/"' not in html
        assert "Менеджер</span>" not in html


def test_removing_from_group_takes_rights_away_on_next_request(data):
    call_command("setup_roles", "anna")
    client = logged_in(data["anna"])
    url = f"/bookings/{data['foreign'].pk}/"
    assert client.get(url).status_code == 200
    data["anna"].groups.clear()
    assert client.get(url).status_code == 404
    assert "Менеджер</span>" not in squashed(client.get("/"))


def test_context_processor_is_connected_and_returns_flag(data, settings):
    processors = settings.TEMPLATES[0]["OPTIONS"]["context_processors"]
    assert "users.context_processors.navigation_context" in processors
    assert "django.contrib.auth.context_processors.auth" in processors
    request = RequestFactory().get("/")
    assert navigation_context(request) == {"is_manager": False}
    request.user = AnonymousUser()
    assert navigation_context(request) == {"is_manager": False}
    call_command("setup_roles", "anna")
    request.user = fresh(data["anna"])
    assert navigation_context(request) == {"is_manager": True}


def test_superuser_has_all_rights(data):
    root = User.objects.create_superuser("root", "root@example.test", "x", name="Админ")
    assert logged_in(root).get(f"/bookings/{data['foreign'].pk}/").status_code == 200
