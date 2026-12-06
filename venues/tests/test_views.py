"""ПР15: страницы приложения venues: списки, карточка площадки, ответ 404."""

import pytest
from django.urls import reverse


def template_names(response):
    return [template.name for template in response.templates]


def test_venues_list_opens(client, db):
    response = client.get(reverse("venues:list"))
    assert response.status_code == 200
    assert "venues/venue_list.html" in template_names(response)


def test_venues_list_contains_venue(client, venue):
    response = client.get(reverse("venues:list"))
    assert venue in response.context["venues"]
    assert venue.name in response.content.decode()


def test_venues_list_filters_by_capacity(client, venue, another_venue):
    """Площадка вместимостью 500 не проходит фильтр «не менее 1000»."""
    response = client.get(reverse("venues:list"), {"min_capacity": 1000})
    names = [item.name for item in response.context["venues"]]
    assert names == [another_venue.name]


def test_venues_list_reports_invalid_capacity(client, venue):
    response = client.get(reverse("venues:list"), {"min_capacity": "много"})
    assert response.status_code == 200
    assert response.context["filter_error"]


def test_venue_detail_opens_by_slug(client, venue):
    response = client.get(venue.get_absolute_url())
    assert response.status_code == 200
    assert response.context["venue"] == venue
    assert "venues/venue_detail.html" in template_names(response)


def test_venue_detail_shows_upcoming_booking_and_current_availability(client, venue, booking):
    """Бронирование на завтра попадает в «ближайшие», а на сегодня площадка свободна."""
    response = client.get(venue.get_absolute_url())
    assert list(response.context["upcoming_bookings"]) == [booking]
    assert response.context["available"] is True


def test_unknown_slug_gives_404(client, db):
    response = client.get(reverse("venues:detail", kwargs={"slug": "net-takoi"}))
    assert response.status_code == 404


def test_old_numeric_address_redirects_permanently_to_slug(client, venue):
    response = client.get(reverse("venues:detail_by_id", kwargs={"venue_id": venue.pk}))
    assert response.status_code == 301
    assert response.url == venue.get_absolute_url()


def test_free_venues_page_without_parameters_shows_only_form(client, db):
    response = client.get(reverse("venues:available"))
    assert response.status_code == 200
    assert response.context["searched"] is False


def test_free_venues_excludes_venue_with_active_booking(client, booking, another_venue):
    response = client.get(reverse("venues:available"), {"date": booking.booking_date.isoformat()})
    assert list(response.context["venues"]) == [another_venue]


@pytest.mark.parametrize("fixture_name", ["cancelled_booking", "completed_booking"])
def test_free_venues_includes_venue_with_inactive_booking(client, fixture_name, request, venue):
    inactive = request.getfixturevalue(fixture_name)
    response = client.get(reverse("venues:available"), {"date": inactive.booking_date.isoformat()})
    assert venue in response.context["venues"]
