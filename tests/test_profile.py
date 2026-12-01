"""ПР14: просмотр и редактирование собственного профиля."""

import pytest
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import UpdateView

from users.forms import UserProfileForm
from users.views import ProfileUpdateView

pytestmark = pytest.mark.django_db

URL = "/users/profile/"
PASSWORD = "Fest-Test-2026"
User = get_user_model()


@pytest.fixture
def anna():
    return User.objects.create_user("anna", "anna@example.test", PASSWORD, name="Анна")


@pytest.fixture
def boris():
    return User.objects.create_user("boris", "boris@example.test", PASSWORD, name="Борис")


def squashed(response):
    return " ".join(response.content.decode().split())


def test_form_and_view_classes():
    assert issubclass(UserProfileForm, forms.ModelForm)
    assert UserProfileForm.Meta.model is User
    assert UserProfileForm.Meta.fields == ("name", "email")
    assert issubclass(ProfileUpdateView, UpdateView)
    mro = ProfileUpdateView.__mro__
    assert mro.index(LoginRequiredMixin) < mro.index(UpdateView)


def test_anonymous_user_is_redirected_to_login(client, anna):
    for response in (client.get(URL), client.post(URL, {"name": "x", "email": "x@example.test"})):
        assert response.status_code == 302
        assert response.url == f"/users/login/?next={URL}"
    anna.refresh_from_db()
    assert anna.name == "Анна"


def test_profile_shows_login_name_and_email_with_readonly_login(client, anna):
    client.force_login(anna)
    html = squashed(client.get(URL))
    assert "<title>Мой профиль – Festival Venue Service</title>" in html
    assert 'value="anna" readonly' in html
    assert 'value="Анна"' in html and 'value="anna@example.test"' in html
    assert 'name="username"' not in html
    assert f'href="{URL}">Мой профиль</a>' in html


def test_valid_post_changes_name_and_email_only(client, anna):
    client.force_login(anna)
    response = client.post(
        URL,
        {
            "name": "Анна Смирнова",
            "email": "new@example.test",
            "username": "hacker",
            "is_staff": "on",
            "is_superuser": "on",
        },
        follow=True,
    )
    assert response.redirect_chain == [(URL, 302)]
    assert "Профиль сохранён." in squashed(response)
    anna.refresh_from_db()
    assert (anna.name, anna.email) == ("Анна Смирнова", "new@example.test")
    assert anna.username == "anna" and not anna.is_staff and not anna.is_superuser
    assert anna.check_password(PASSWORD)


def test_only_own_profile_is_changed(client, anna, boris):
    client.force_login(anna)
    client.post(URL, {"name": "Новое имя", "email": "anna@example.test", "id": boris.pk})
    anna.refresh_from_db()
    boris.refresh_from_db()
    assert anna.name == "Новое имя" and boris.name == "Борис"


@pytest.mark.parametrize(
    ("data", "field"),
    [
        ({"name": "", "email": "anna@example.test"}, "name"),
        ({"name": "Анна", "email": ""}, "email"),
        ({"name": "Анна", "email": "bad"}, "email"),
        ({"name": "Анна", "email": "Boris@example.test"}, "email"),
    ],
    ids=["no-name", "no-email", "bad-email", "taken-email"],
)
def test_invalid_profile_data_is_rejected(client, anna, boris, data, field):
    client.force_login(anna)
    response = client.post(URL, data)
    assert response.status_code == 200
    assert field in response.context["form"].errors
    # Навигация показывает сохранённое имя, а не отклонённые данные формы.
    assert response.context["user"].name == "Анна"
    anna.refresh_from_db()
    assert (anna.name, anna.email) == ("Анна", "anna@example.test")


def test_own_email_can_be_kept(client, anna):
    client.force_login(anna)
    assert client.post(URL, {"name": "Анна", "email": "anna@example.test"}).status_code == 302
