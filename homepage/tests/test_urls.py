"""ПР15: маршрут главной страницы."""

from django.urls import resolve, reverse

from homepage import views


def test_homepage_url():
    assert reverse("homepage:index") == "/"


def test_root_path_resolves_to_home_page_view():
    match = resolve("/")
    assert match.view_name == "homepage:index"
    assert match.func.view_class is views.HomePageView
