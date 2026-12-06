"""ПР15: маршруты приложения venues."""

import pytest
from django.urls import resolve, reverse

from venues import views


def test_venues_list_url():
    assert reverse("venues:list") == "/venues/"


def test_available_url():
    assert reverse("venues:available") == "/venues/available/"


def test_create_url():
    assert reverse("venues:create") == "/venues/create/"


def test_detail_url_uses_slug():
    assert reverse("venues:detail", kwargs={"slug": "park-1"}) == "/venues/park-1/"


def test_update_url_uses_slug():
    assert reverse("venues:update", kwargs={"slug": "park-1"}) == "/venues/park-1/edit/"


def test_old_numeric_url_is_kept():
    assert reverse("venues:detail_by_id", kwargs={"venue_id": 7}) == "/venues/7/"


@pytest.mark.parametrize(
    ("path", "view_name"),
    [
        ("/venues/", "venues"),
        ("/venues/available/", "available"),
        ("/venues/park-1/", "VenueDetailView"),
        ("/venues/park-1/edit/", "VenueUpdateView"),
        ("/venues/create/", "VenueCreateView"),
    ],
)
def test_paths_resolve_to_expected_views(path, view_name):
    match = resolve(path)
    func = match.func
    assert getattr(func, "view_class", func).__name__ == view_name
    assert match.app_name == "venues"
    assert hasattr(views, view_name)
