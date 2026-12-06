"""ПР14: вход, выход и отображение состояния авторизации в навигации."""

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import resolve, reverse

from users.forms import LoginForm

pytestmark = pytest.mark.django_db

PASSWORD = "Fest-Test-2026"
LOGIN = "/users/login/"
LOGOUT = "/users/logout/"


@pytest.fixture
def anna():
    return get_user_model().objects.create_user(
        "anna", "anna@example.test", PASSWORD, name="Анна Петрова"
    )


def squashed(response):
    return " ".join(response.content.decode().split())


def test_settings_and_route_names():
    assert settings.LOGIN_URL == "users:login"
    assert settings.LOGIN_REDIRECT_URL == "homepage:index"
    assert settings.LOGOUT_REDIRECT_URL == "homepage:index"
    assert reverse("users:login") == LOGIN
    assert reverse("users:logout") == LOGOUT


def test_routes_use_django_views_and_form_based_on_authentication_form():
    assert resolve(LOGIN).func.view_class is LoginView
    assert resolve(LOGOUT).func.view_class is LogoutView
    assert issubclass(LoginForm, AuthenticationForm)
    # Сообщения базового класса не потеряны при замене текста ошибки входа.
    assert "inactive" in LoginForm.error_messages


def test_login_page_uses_own_form_template_and_site_name(client):
    response = client.get(LOGIN)
    assert response.status_code == 200
    assert isinstance(response.context["form"], LoginForm)
    assert "registration/login.html" in [t.name for t in response.templates]
    html = squashed(response)
    assert "<title>Вход – Festival Venue Service</title>" in html
    assert "csrfmiddlewaretoken" in html


def test_valid_credentials_log_in_and_redirect_home(client, anna):
    response = client.post(LOGIN, {"username": "anna", "password": PASSWORD})
    assert response.status_code == 302 and response.url == "/"
    assert client.session["_auth_user_id"] == str(anna.pk)


def test_login_respects_safe_next_parameter(client, anna):
    response = client.post(
        LOGIN, {"username": "anna", "password": PASSWORD, "next": "/bookings/statistics/"}
    )
    assert response.url == "/bookings/statistics/"


def test_login_ignores_next_pointing_to_another_site(client, anna):
    response = client.post(
        LOGIN, {"username": "anna", "password": PASSWORD, "next": "https://evil.example/"}
    )
    assert response.url == "/"


def test_wrong_password_shows_error_and_does_not_log_in(client, anna):
    response = client.post(LOGIN, {"username": "anna", "password": "wrong"})
    assert response.status_code == 200
    assert "Неверный логин или пароль." in squashed(response)
    assert "_auth_user_id" not in client.session


def test_inactive_user_cannot_log_in(client, anna):
    anna.is_active = False
    anna.save()
    client.post(LOGIN, {"username": "anna", "password": PASSWORD})
    assert "_auth_user_id" not in client.session


def test_logout_requires_post_and_ends_session(client, anna):
    client.force_login(anna)
    assert client.get(LOGOUT).status_code == 405
    assert "_auth_user_id" in client.session
    response = client.post(LOGOUT)
    assert response.status_code == 302 and response.url == "/"
    assert "_auth_user_id" not in client.session


def test_navigation_for_anonymous_user(client):
    html = squashed(client.get("/"))
    assert f'href="{LOGIN}">Войти</a>' in html
    assert "Выйти" not in html


def test_navigation_for_authenticated_user(client, anna):
    client.force_login(anna)
    html = squashed(client.get("/"))
    assert "Анна Петрова" in html
    assert f'action="{LOGOUT}"' in html and "Выйти" in html
    assert ">Войти</a>" not in html
