"""ПР15: главная страница: статус, шаблон, контекст и общие данные навигации."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from festivals.models import Festival


def test_homepage_opens(client, db):
    assert client.get(reverse("homepage:index")).status_code == 200


def test_homepage_uses_correct_template(client, db):
    response = client.get(reverse("homepage:index"))
    names = [template.name for template in response.templates]
    assert "homepage/index.html" in names
    assert "base.html" in names


def test_homepage_counts_only_active_bookings(
    client, booking, cancelled_booking, completed_booking
):
    response = client.get(reverse("homepage:index"))
    assert response.context["active_bookings_count"] == 1


def test_homepage_shows_nearest_festivals(client, festival):
    response = client.get(reverse("homepage:index"))
    assert list(response.context["next_festivals"]) == [festival]
    assert festival.name in response.content.decode()


def test_homepage_does_not_show_past_festivals(client, organizer):
    Festival.objects.create(
        name="Давно прошёл",
        date=timezone.localdate() - timedelta(days=30),
        expected_attendees=10,
        organizer=organizer,
    )
    response = client.get(reverse("homepage:index"))
    assert list(response.context["next_festivals"]) == []


def test_homepage_shows_at_most_three_festivals(client, organizer):
    for number in range(5):
        Festival.objects.create(
            name=f"Фестиваль {number}",
            date=timezone.localdate() + timedelta(days=number),
            expected_attendees=10,
            organizer=organizer,
        )
    assert len(client.get(reverse("homepage:index")).context["next_festivals"]) == 3


def test_context_processor_adds_site_name_and_venues_count(client, venue, another_venue):
    response = client.get(reverse("homepage:index"))
    assert response.context["site_name"] == "Festival Venue Service"
    assert response.context["venues_count"] == 2


def test_homepage_is_open_for_authenticated_user(authenticated_client):
    assert authenticated_client.get(reverse("homepage:index")).status_code == 200


def test_navigation_for_anonymous_user_offers_login_and_registration(client, db):
    html = client.get(reverse("homepage:index")).content.decode()
    assert reverse("users:login") in html and reverse("users:register") in html
    assert "Выйти" not in html


def test_navigation_for_authenticated_user_shows_name_and_logout(authenticated_client, user):
    html = authenticated_client.get(reverse("homepage:index")).content.decode()
    assert user.name in html and "Выйти" in html
    assert reverse("users:register") not in html
