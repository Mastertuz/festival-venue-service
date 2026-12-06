"""ПР15: маршруты приложения users."""

import pytest
from django.urls import resolve, reverse


@pytest.mark.parametrize(
    ("name", "path"),
    [
        ("users:login", "/users/login/"),
        ("users:logout", "/users/logout/"),
        ("users:register", "/users/register/"),
        ("users:register_done", "/users/register-done/"),
        ("users:profile", "/users/profile/"),
        ("users:password_change", "/users/password-change/"),
        ("users:password_change_done", "/users/password-change/done/"),
        ("users:password_reset", "/users/password-reset/"),
        ("users:password_reset_done", "/users/password-reset/done/"),
        ("users:password_reset_complete", "/users/password-reset/complete/"),
    ],
)
def test_route_names_give_expected_paths(name, path):
    assert reverse(name) == path
    assert resolve(path).view_name == name


def test_password_reset_confirm_takes_uid_and_token():
    url = reverse("users:password_reset_confirm", kwargs={"uidb64": "MQ", "token": "abc-123"})
    assert url == "/users/password-reset/MQ/abc-123/"
